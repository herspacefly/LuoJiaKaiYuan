"""Opt-in Windows acceptance: restart actual services and verify durable community state."""
import subprocess
import uuid
import sys
from pathlib import Path
import httpx


def run():
    if sys.platform != "win32":
        raise RuntimeError("此探针使用 Windows 启停脚本；Linux 请按 README 手动重启验收")
    root = Path(__file__).parents[2]
    base = "http://127.0.0.1:8000/api/v1"
    project_id = None
    with httpx.Client(base_url=base + "/", timeout=120, trust_env=False) as client:
        def request(method, path, **kwargs):
            response = client.request(method, path, **kwargs)
            if response.status_code >= 400:
                raise RuntimeError(f"验收 API 失败：{path}，状态 {response.status_code}")
            return response.json()
        session = request("POST", "auth/login", json={"username": "student", "password": "Luojia!Demo2026"})
        client.headers["X-CSRF-Token"] = session["csrf"]
        repo = "restart-check-" + uuid.uuid4().hex[:8]
        try:
            project = request("POST", "open/projects", json={"name": "重启验收临时仓库", "repo": repo})
            project_id = project["id"]
            endpoint = f"open/projects/{project_id}"
            topic = request("POST", endpoint + "/discussions", json={"title": "持久化检查", "body": "重启后保留", "category": "问题"})
            response = request("POST", endpoint + f"/discussions/{topic['id']}/replies", json={"body": "已确认"})
            answer_id = response["replies"][0]["id"]
            request("PATCH", endpoint + f"/discussions/{topic['id']}", json={"locked": True, "answer_id": answer_id})
            yaml = "name: 持久化检查\non: [push]\njobs:\n  check:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo check\n"
            workflow = request("PUT", endpoint + "/workflows", json={"path": ".gitea/workflows/check.yml", "content": yaml, "enabled": True})
            release = request("POST", endpoint + "/releases", json={"tag_name": "v1", "name": "私有验收版本", "draft": False})
            asset = request("POST", endpoint + f"/releases/{release['id']}/assets", files={"file": ("probe.bin", b"\x00\xffpersist", "application/octet-stream")})
            for script in ("stop.ps1", "start.ps1"):
                result = subprocess.run(["pwsh", "-NoProfile", "-File", str(root / "scripts" / script)], cwd=root,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                if result.returncode:
                    raise RuntimeError("服务启停验收失败，请查看本地日志")
            restored = request("GET", endpoint + "/discussions")[0]
            assert restored["locked"] and restored["answer_id"] == answer_id and restored["replies"][0]["body"] == "已确认"
            state = request("GET", endpoint + "/workflows")
            assert state["workflows"][0]["enabled"] is True and state["runs"] == [] and not state["executor_available"]
            assert request("GET", endpoint + "/file", params={"path": ".gitea/workflows/check.yml"})["text"] == yaml
            result = client.post(endpoint + f"/workflows/{workflow['id']}/run")
            assert result.status_code == 503
            download = client.get(endpoint + f"/releases/{release['id']}/assets/{asset['id']}/download")
            assert download.status_code == 200 and download.content == b"\x00\xffpersist", download.text
            print("真实服务重启检查通过：讨论、答案、锁定、流程启用状态、Git YAML、私有 Release 附件均保留；执行入口返回 503。")
        finally:
            if project_id:
                request("DELETE", f"open/projects/{project_id}")
                print("重启验收临时仓库及社区内容已清理。")


if __name__ == "__main__":
    run()
