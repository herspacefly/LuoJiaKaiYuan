"""Reviewed synthetic probes; execute ONLY inside the disposable guest VM."""
import errno
import fcntl
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time

PREFIX = "LJ_B04_GUEST "
MARKER = Path("/var/tmp/luojia-b04-previous-job")


def connect_denied(target, factory=socket.socket):
    family = socket.AF_INET6 if ":" in target["address"] else socket.AF_INET
    try:
        with factory(family, socket.SOCK_STREAM) as client:
            client.settimeout(2)
            client.connect((target["address"], target["port"]))
    except OSError as error:
        # A timeout/refused port could be a broken target and is NOT isolation proof.
        return {"name": target["name"], "errno": error.errno,
                "passed": error.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EACCES, errno.EPERM)}
    return {"name": target["name"], "errno": 0, "passed": False}


def socket_denied(path):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(1)
            client.connect(path)
    except OSError as error:
        return {"path": path, "errno": error.errno,
                "passed": error.errno in (errno.ENOENT, errno.EACCES, errno.EPERM)}
    return {"path": path, "errno": 0, "passed": False}


def emit(run_id, mode, checks):
    print(PREFIX + json.dumps({"run_id": run_id, "mode": mode, "checks": checks,
                              "passed": bool(checks) and all(c["passed"] for c in checks)},
                             sort_keys=True), flush=True)


def main(config):
    mode, run_id = config["mode"], config["run_id"]
    checks = []
    if mode.startswith("baseline"):
        checks.extend(connect_denied(t) for t in config["denied_targets"])
        checks.extend(socket_denied(p) for p in ("/run/docker.sock", "/var/run/docker.sock",
                                               "/run/containerd/containerd.sock", "/run/libvirt/libvirt-sock"))
        checks.append({"name": "no-network-device", "passed": set(os.listdir("/sys/class/net")) == {"lo"}})
        mounts = Path("/proc/mounts").read_text()
        checks.append({"name": "no-shared-filesystem", "passed": not any(
            word in mounts for word in (" virtiofs ", " 9p ", " nfs ", " cifs "))})
        checks.append({"name": "no-previous-marker", "passed": not MARKER.exists()})
        MARKER.write_text("synthetic-marker-" + run_id)
        checks.append({"name": "marker-written", "passed": MARKER.read_text() == "synthetic-marker-" + run_id})
    elif mode == "disk":
        # Only the separate throwaway block disk. Never fill the platform or root disk.
        with open("/dev/vdc", "r+b", buffering=0) as disk:
            size = struct.unpack("Q", fcntl.ioctl(disk, 0x80081272, bytes(8)))[0]
            checks.append({"name": "disk-size", "bytes": size, "passed": size == 4 * 1024**3})
            os.pwrite(disk.fileno(), b"b04-last-block".ljust(4096, b"\0"), size - 4096)
            try:
                os.pwrite(disk.fileno(), bytes(4096), size)
                denied = False
                code = 0
            except OSError as error:
                code = error.errno
                denied = code == errno.ENOSPC
            checks.append({"name": "disk-over-boundary", "errno": code, "passed": denied})
    elif mode == "memory":
        total = int(Path("/proc/meminfo").read_text().split("MemTotal:")[1].split()[0]) * 1024
        checks.append({"name": "guest-memory-limit", "bytes": total,
                       "passed": 1024**3 < total <= 2 * 1024**3})
        # Protect the trusted guest supervisor; only its child is expendable.
        Path("/proc/self/oom_score_adj").write_text("-1000")
        script = ("from pathlib import Path; Path('/proc/self/oom_score_adj').write_text('1000'); "
                  "a=[]\nfor _ in range(256): a.append(bytearray(16*1024*1024))\n")
        try:
            result = subprocess.run([sys.executable, "-c", script], timeout=45, check=False,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            checks.append({"name": "guest-oom-kills-child", "returncode": result.returncode,
                           "passed": result.returncode == -9})
        except subprocess.TimeoutExpired:
            checks.append({"name": "guest-oom-kills-child", "passed": False})
    elif mode == "cpu":
        checks.append({"name": "guest-vcpus", "count": os.cpu_count(), "passed": os.cpu_count() == 2})
        script = "import time\nend=time.monotonic()+8\nwhile time.monotonic()<end: pass\n"
        children = [subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL) for _ in range(4)]
        checks.append({"name": "cpu-load-completed", "passed": all(p.wait(timeout=20) == 0 for p in children)})
    elif mode == "timeout":
        emit(run_id, mode, [{"name": "timeout-armed", "passed": True}])
        # Surviving child verifies systemd KillMode=control-group, outside this guest too.
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        time.sleep(600)
        return 1
    else:
        return 1
    emit(run_id, mode, checks)
    return 0 if all(c["passed"] for c in checks) else 1


if __name__ == "__main__":
    try:
        sys.exit(main(json.loads(Path(sys.argv[1]).read_text())))
    except Exception as error:
        print(PREFIX + json.dumps({"passed": False, "error_type": type(error).__name__}), flush=True)
        sys.exit(1)
