from pathlib import Path
from urllib.parse import urlparse
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    app_name: str = "珞珈开源"
    database_url: str = "sqlite:///./.data/luojia.db"
    gitea_url: str = "http://127.0.0.1:3001"
    gitea_binary: str = "E:/Software_after2026/Gitea/gitea.exe"
    gitea_token_file: str = ".data/gitea-admin-token"
    gitea_token: str = ""
    gitea_webhook_secret_file: str = ".data/gitea-webhook-secret"
    ai_mode: str = "development"
    ai_base_url: str = ""
    ai_model: str = ""
    ai_api_key: str = ""
    ai_timeout: float = 90
    ai_campus_hosts: str = "localhost,127.0.0.1"
    session_hours: int = 24
    sso_enabled: bool = False

    @property
    def token(self):
        path = ROOT / self.gitea_token_file
        return self.gitea_token or (path.read_text(encoding="utf-8-sig").strip() if path.exists() else "")

    @property
    def webhook_secret(self):
        path = ROOT / self.gitea_webhook_secret_file
        return path.read_text(encoding="utf-8-sig").strip() if path.exists() else ""

    @property
    def ai_error(self):
        if not self.ai_base_url or not self.ai_model:
            return "尚未配置模型地址和模型名称"
        parsed = urlparse(self.ai_base_url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return "模型地址必须是有效的 HTTP/HTTPS 地址"
        if self.ai_mode not in ("development", "campus"):
            return "AI_MODE 必须是 development 或 campus"
        if self.ai_mode == "campus" and parsed.hostname not in {
            x.strip() for x in self.ai_campus_hosts.split(",") if x.strip()
        }:
            return "校内模式禁止连接未批准的模型主机"
        return ""


settings = Settings()

