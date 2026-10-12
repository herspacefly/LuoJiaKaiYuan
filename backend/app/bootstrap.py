"""供 Linux / 手动部署复用的 Gitea 初始化；Windows 启动脚本执行等价流程。"""
import json
import secrets
import subprocess
from pathlib import Path
from .config import ROOT, settings
from .gitea import git


def write_private(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def prepare_gitea():
    directory = ROOT / ".data" / "gitea"
    directory.mkdir(parents=True, exist_ok=True)
    config = directory / "app.ini"
    binary = Path(settings.gitea_binary).expanduser().resolve()
    if not binary.is_file():
        raise RuntimeError("GITEA_BINARY 不存在，请先安装官方 Gitea 二进制并修改 .env")
    hook = ROOT / settings.gitea_webhook_secret_file
    if not hook.exists():
        write_private(hook, secrets.token_hex(32))
    def command(*args):
        result = subprocess.run([str(binary), "--work-path", str(directory), "--config", str(config), *args],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode:
            raise RuntimeError("Gitea 初始化失败，请检查配置、数据库和服务账号是否已经存在")
    if not config.exists():
        write_private(config, f"""APP_NAME = 珞珈开源 Git
RUN_MODE = prod
[server]
DOMAIN = 127.0.0.1
HTTP_ADDR = 127.0.0.1
HTTP_PORT = 3001
ROOT_URL = http://127.0.0.1:3001/
DISABLE_SSH = true
APP_DATA_PATH = {(directory / 'data').as_posix()}
[database]
DB_TYPE = sqlite3
PATH = {(directory / 'gitea.db').as_posix()}
[repository]
ROOT = {(directory / 'repositories').as_posix()}
DEFAULT_BRANCH = main
[security]
INSTALL_LOCK = true
SECRET_KEY = {secrets.token_hex(32)}
INTERNAL_TOKEN = {secrets.token_hex(32)}
EGRESS_MODE = strict
ALLOWED_HOST_LIST = 127.0.0.1:8000
[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = false
[migrations]
EGRESS_MODE = strict
ALLOWED_HOST_LIST = 127.0.0.1:3001
[repository.release]
FILE_MAX_SIZE = 100
[actions]
ENABLED = false
[log]
MODE = console
LEVEL = Warn
""")
        command("migrate")
    content = config.read_text(encoding="utf-8-sig")
    import re
    content = re.sub(r"(?im)^REQUIRE_SIGNIN_VIEW\s*=.*$", "REQUIRE_SIGNIN_VIEW = false", content)
    if "[repository.release]" not in content:
        content += "\n[repository.release]\nFILE_MAX_SIZE = 100\n"
    if "[migrations]" not in content:
        content += "\n[migrations]\nEGRESS_MODE = strict\nALLOWED_HOST_LIST = 127.0.0.1:3001\n"
    write_private(config, content)
    account = ROOT / ".data" / "gitea-service-account.json"
    if not account.exists():
        password = "Lj!" + secrets.token_urlsafe(32)
        command("admin", "user", "create", "--username", "luojia-service", "--password", password,
                "--email", "service@luojia.local", "--admin", "--must-change-password=false")
        write_private(account, json.dumps({"username": "luojia-service", "password": password}))
    print("Gitea 本地配置与服务账号已准备，请启动 Gitea 后运行 gitea-token。")


def initialize_gitea_token():
    path = ROOT / settings.gitea_token_file
    if not settings.token:
        account = json.loads((ROOT / ".data" / "gitea-service-account.json").read_text(encoding="utf-8-sig"))
        response = git.request("POST", "/users/" + account["username"] + "/tokens",
                               basic=(account["username"], account["password"]),
                               json={"name": "luojia-" + secrets.token_hex(8), "scopes": ["all"]})
        write_private(path, response["sha1"])
    print("Gitea 集成令牌已保存到本地私有配置。")
