"""Single-host durable queue. All API/worker processes use this one SQLite file."""

import json
import os
from pathlib import Path
import secrets
import sqlite3
import time
from contextlib import contextmanager
from cryptography.fernet import Fernet
from .git_sync import SyncError

TERMINAL = ("Succeeded", "Failed")


class Queue:
    def __init__(self, folder, key, max_pending=100, ttl=3600):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        stat = self.folder.stat()
        if (
            self.folder.is_symlink()
            or stat.st_uid != os.getuid()
            or stat.st_mode & 0o077
        ):
            raise ValueError("Queue directory must be private and owned by service UID")
        self.path = self.folder / "tasks.sqlite3"
        self.cipher = Fernet(key)
        self.max_pending = max_pending
        self.ttl = ttl
        if not self.path.exists():
            try:
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                os.close(fd)
            except FileExistsError:
                pass
        if (
            self.path.is_symlink()
            or self.path.stat().st_uid != os.getuid()
            or self.path.stat().st_mode & 0o077
        ):
            raise ValueError("Queue database must be private")
        with self.db() as db:
            schema = """
CREATE TABLE IF NOT EXISTS tasks (
 id TEXT PRIMARY KEY, actor INTEGER NOT NULL, repo INTEGER NOT NULL, request_key TEXT NOT NULL,
 state TEXT NOT NULL, phase TEXT NOT NULL, code TEXT NOT NULL, detail TEXT NOT NULL,
 manifest TEXT NOT NULL, credentials BLOB, created REAL NOT NULL, updated REAL NOT NULL,
 lease REAL NOT NULL DEFAULT 0, worker TEXT, changed INTEGER NOT NULL DEFAULT 0,
 UNIQUE(actor,request_key));
CREATE UNIQUE INDEX IF NOT EXISTS active_repo ON tasks(repo) WHERE state IN ('Queued','Running');
"""
            for statement in schema.split(";"):
                if statement.strip():
                    db.execute(statement)

            if "changed" not in {
                row[1] for row in db.execute("PRAGMA table_info(tasks)")
            }:
                db.execute(
                    "ALTER TABLE tasks ADD COLUMN changed INTEGER NOT NULL DEFAULT 0"
                )

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _reap(self, db, now):
        db.execute(
            "UPDATE tasks SET state='Failed',phase='expired',code='WORKER_LOST',detail='',changed=1,credentials=NULL,worker=NULL,updated=? WHERE state='Running' AND lease<?",
            (now, now),
        )
        db.execute(
            "UPDATE tasks SET state='Failed',phase='expired',code='QUEUE_EXPIRED',detail='',credentials=NULL,updated=? WHERE state='Queued' AND created<?",
            (now, now - self.ttl),
        )
        db.execute(
            "DELETE FROM tasks WHERE state IN ('Succeeded','Failed') AND updated<?",
            (now - 7 * 86400,),
        )

    def enqueue(self, actor, repo, key, manifest, credentials):
        now = time.time()
        with self.db() as db:
            self._reap(db, now)
            old = db.execute(
                "SELECT id,repo FROM tasks WHERE actor=? AND request_key=?",
                (actor, key),
            ).fetchone()
            if old:
                if old["repo"] != repo:
                    raise SyncError("IDEMPOTENCY_CONFLICT")
                return old["id"]
            if db.execute(
                "SELECT 1 FROM tasks WHERE repo=? AND state IN ('Queued','Running')",
                (repo,),
            ).fetchone():
                raise SyncError("REPO_BUSY")
            if (
                db.execute("SELECT count(*) FROM tasks").fetchone()[0] >= 10000
                or db.execute(
                    "SELECT count(*) FROM tasks WHERE state IN ('Queued','Running')"
                ).fetchone()[0]
                >= self.max_pending
            ):
                raise SyncError("QUEUE_FULL")
            # Bound one actor independently of the global queue budget.
            if (
                db.execute(
                    "SELECT count(*) FROM tasks WHERE actor=? AND created>?",
                    (actor, now - 3600),
                ).fetchone()[0]
                >= 20
            ):
                raise SyncError("RATE_LIMITED")
            identifier = secrets.token_urlsafe(24)
            blob = self.cipher.encrypt(json.dumps(credentials).encode())
            db.execute(
                "INSERT INTO tasks(id,actor,repo,request_key,state,phase,code,detail,manifest,credentials,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    identifier,
                    actor,
                    repo,
                    key,
                    "Queued",
                    "queued",
                    "",
                    "",
                    json.dumps(manifest),
                    blob,
                    now,
                    now,
                ),
            )
            return identifier

    def get(self, identifier):
        with self.db() as db:
            self._reap(db, time.time())
            row = db.execute("SELECT * FROM tasks WHERE id=?", (identifier,)).fetchone()
            return dict(row) if row else None

    def claim(self, budget):
        with self.db() as db:
            now = time.time()
            self._reap(db, now)
            row = db.execute(
                "SELECT * FROM tasks WHERE state='Queued' ORDER BY created,id LIMIT 1"
            ).fetchone()
            if not row:
                return None
            worker = secrets.token_hex(16)
            db.execute(
                "UPDATE tasks SET state='Running',phase='authorize',worker=?,lease=?,updated=? WHERE id=?",
                (worker, now + budget + 60, now, row["id"]),
            )
            result = dict(row)
            result["worker"] = worker
            return result

    def progress(self, job, phase):
        with self.db() as db:
            cur = db.execute(
                "UPDATE tasks SET phase=?,updated=? WHERE id=? AND state='Running' AND worker=? AND lease>?",
                (phase, time.time(), job["id"], job["worker"], time.time()),
            )
            if cur.rowcount != 1:
                raise SyncError("TASK_EXPIRED")

    def finish(self, job, result):
        with self.db() as db:
            db.execute(
                "UPDATE tasks SET state=?,phase=?,code=?,detail=?,changed=?,credentials=NULL,worker=NULL,updated=? WHERE id=? AND state='Running' AND worker=?",
                (
                    "Succeeded" if result["ok"] else "Failed",
                    result["phase"],
                    result["code"],
                    result.get("error_log", ""),
                    int(result.get("target_may_have_changed", False)),
                    time.time(),
                    job["id"],
                    job["worker"],
                ),
            )
