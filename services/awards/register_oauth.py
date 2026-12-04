"""One-time on-host confidential OAuth registration using a dedicated Gitea owner.

Run on the instance through Workbench. No account or application secrets are printed.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import secrets
import subprocess


HTTP_HELPER = """
import json, sys
from urllib.request import Request, urlopen
config = json.load(sys.stdin)
req = Request(config["url"], method=config["method"],
              headers=config["headers"], data=config.get("body", "").encode() or None)
with urlopen(req, timeout=10) as response:
    sys.stdout.write(response.read().decode())
"""


def capture(*args, **kwargs):
    proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kwargs)
    if proc.returncode:
        raise RuntimeError("Subprocess failed: " + " ".join(args[:3]))
    return proc.stdout.decode().strip()


def register(args):
    def cli(*options):
        return capture("docker", "exec", "-u", "git", args.gitea, "gitea", "admin", "user", *options)

    def api(method, path, auth, payload=None):
        params = {"method": method, "url": args.gitea_origin + "/api/v1" + path,
                  "headers": {"Authorization": auth, "Accept": "application/json"}}
        if payload is not None:
            params["body"] = json.dumps(payload)
            params["headers"]["Content-Type"] = "application/json"
        raw = capture("docker", "run", "--rm", "-i", "--network", args.network,
                      "--entrypoint", "python", args.image, "-c", HTTP_HELPER, input=json.dumps(params).encode())
        return json.loads(raw) if raw else None

    config = Path(args.config)
    if config.exists():
        raise RuntimeError("OAuth configuration already exists")
    password = secrets.token_urlsafe(36)
    basic = "Basic " + base64.b64encode((args.owner + ":" + password).encode()).decode()
    cli("create", "--username", args.owner, "--email", args.email,
        "--password", password, "--restricted", "--must-change-password=false")
    token_name = "awards-registration"
    token = cli("generate-access-token", "--username", args.owner, "--token-name", token_name,
                "--scopes", "write:user", "--raw")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{32,128}", token):
        raise RuntimeError("Unexpected Gitea bootstrap token format")
    try:
        client = api("POST", "/user/applications/oauth2", "token " + token, {
            "name": "珞珈开源 · 获奖看板",
            "redirect_uris": [args.origin + "/awards/auth/callback"],
            "confidential_client": True,
        })
        if not client.get("client_id") or not client.get("client_secret"):
            raise RuntimeError("Gitea registration response is incomplete")
        values = {
            "AWARDS_ORIGIN": args.origin, "AWARDS_GITEA_ORIGIN": args.gitea_origin,
            "AWARDS_CLIENT_ID": client["client_id"], "AWARDS_CLIENT_SECRET": client["client_secret"],
            "AWARDS_SECRET": secrets.token_urlsafe(48),
            "AWARDS_TOKEN_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        }
        descriptor = os.open(str(config), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w") as out:
            out.write("".join("{}={}\n".format(key, value) for key, value in values.items()))
    finally:
        api("DELETE", "/users/{}/tokens/{}".format(args.owner, token_name), basic)
    print("Awards OAuth application registered. Bootstrap token revoked.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("config", "origin", "gitea", "gitea-origin", "network", "image", "email"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--owner", default="luojia-awards-oauth")
    register(parser.parse_args())
