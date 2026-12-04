"""Run independently: python -m services.upstream_sync.worker (not a web thread)."""

import json
import time
import signal
import shutil
from pathlib import Path
from .api import create_app, load_config, policy_for
from .git_sync import SyncError, synchronize


def run_one(app):
    extension = app.extensions["sync"]
    queue = extension["queue"]
    gitea = extension["gitea"]
    config = extension["config"]
    budget = config.get("total_timeout", 1800)
    job = queue.claim(budget)
    if not job:
        return False

    def verify():
        queue.progress(job, "authorize")
        expires = credentials.get("grant_expires")
        if expires is not None and expires <= int(time.time()):
            raise SyncError("UNAUTHENTICATED")
        actor, repo = gitea.authorized(credentials["platform_token"], job["repo"])
        policy = policy_for(repo, config, extension["registry"])
        if (
            actor["id"] != job["actor"]
            or policy != manifest["upstream"]
            or gitea.origin_url(repo) != manifest["origin"]
            or repo["default_branch"] != manifest["branch"]
        ):
            raise SyncError("POLICY_CHANGED")
        return actor

    result = {
        "ok": False,
        "phase": "authorize",
        "code": "INTERNAL_ERROR",
        "error_log": "",
    }
    job_dir = None
    try:
        candidate = Path(config["work_root"]) / job["id"]
        candidate.mkdir(mode=0o700)
        job_dir = candidate
        manifest = json.loads(job["manifest"])
        credentials = json.loads(queue.cipher.decrypt(job["credentials"]))
        actor = verify()
        # Git identity is explicitly configured; it is not the push credential.
        email = (actor.get("email") if not actor.get("hide_email") else None) or str(
            actor["id"]
        ) + "@users.noreply.local"
        result = synchronize(
            origin=manifest["origin"],
            upstream=manifest["upstream"]["url"],
            target_branch=manifest["branch"],
            upstream_branch=manifest["upstream"].get("branch"),
            login=actor["login"],
            email=email,
            platform_token=credentials["platform_token"],
            upstream_token=credentials["upstream_token"],
            upstream_username=manifest["upstream"].get("username", "x-access-token"),
            ca_file=config.get("ca_file"),
            work_root=job_dir,
            command_timeout=config.get("command_timeout", 300),
            total_timeout=budget,
            progress=lambda phase: queue.progress(job, phase),
            before_push=verify,
        )
    except KeyboardInterrupt:
        result = {
            "ok": False,
            "phase": "interrupted",
            "code": "CANCELLED",
            "error_log": "",
            "target_may_have_changed": True,
        }
        raise
    except SyncError as error:
        result["code"] = error.code
    except Exception as error:
        result["code"] = "WORKER_ERROR"
        result["error_log"] = "worker exception: " + type(error).__name__
    finally:
        if job_dir:
            try:
                shutil.rmtree(job_dir)
            except Exception:
                result["ok"] = False
                result["code"] = "CLEANUP_FAILED"
        queue.finish(job, result)  # Terminal task scrubs encrypted credentials.
    return True


def main():
    app = create_app(load_config())

    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    while True:
        try:
            if not run_one(app):
                time.sleep(1)
        except KeyboardInterrupt:
            break
        except Exception:
            # Storage failures cannot be persisted while the DB is unavailable.
            # Keep the process alive; expired leases fail closed on recovery.
            print("SYNC_QUEUE_UNAVAILABLE", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    main()
