"""Backup before schema changes, including native Git repositories and attachments."""
import shutil
import socket
import sqlite3
from datetime import datetime
from pathlib import Path
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from .config import ROOT, settings


def backup():
    for port in (8000, 3001):
        with socket.socket() as probe:
            probe.settimeout(.3)
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError("完整备份前请先停止本地平台与 Gitea，避免仓库和附件在复制时变化")
    target = ROOT / ".backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target.mkdir(parents=True)
    data = ROOT / ".data"
    if (data / "gitea").exists():
        shutil.copytree(data / "gitea", target / "gitea")
    for path in data.glob("*"):
        if path.is_file() and path.suffix != ".log" and not path.name.startswith("luojia.db"):
            shutil.copy2(path, target / path.name)
    database = settings.database_url.removeprefix("sqlite:///")
    path = Path(database)
    if not path.is_absolute():
        path = ROOT / path
    if path.exists():
        with sqlite3.connect(path) as source, sqlite3.connect(target / "luojia.db") as destination:
            source.backup(destination)
    if (ROOT / ".env").exists():
        shutil.copy2(ROOT / ".env", target / ".env")
    print("完整备份已保存：" + str(target))
    return target


def prepare_database():
    config = Config(str(ROOT / "backend" / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend" / "alembic"))
    head = ScriptDirectory.from_config(config).get_current_head()
    from .db import engine
    from sqlalchemy import text
    with engine.connect() as connection:
        exists = connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table' AND name='users'").first()
        version_table = connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table' AND name='alembic_version'").first()
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar() if version_table else None
    if exists and version != head:
        engine.dispose()
        backup()
    command.upgrade(config, "head")
    print("数据库结构已就绪。")
