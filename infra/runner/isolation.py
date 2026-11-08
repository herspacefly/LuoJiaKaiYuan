"""Trusted configuration only. No repository input, shell, network or VM execution."""
import hashlib
import ipaddress
import json
import re
from pathlib import Path

VERSION = "b04-offline-probe-v1"
MODES = ("baseline-a", "cpu", "memory", "disk", "timeout", "baseline-b")
PACKAGES = ("qemu-system-x86", "qemu-utils", "cloud-image-utils", "genisoimage",
            "systemd", "python3", "gpgv", "ubuntu-cloudimage-keyring")
BUNDLE = ("isolation.py", "manage.py", "launch.py", "guest_probe.py", "verify.py",
          "luojia-b04-probe@.service", "image.lock.json")
ROOT = Path("/opt/luojia-b04")
STATE = Path("/etc/luojia-b04")
IMAGE = Path("/var/lib/luojia-b04/base.img")
GIB = 1024 ** 3


class Refused(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def hex64(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def text(value):
    return isinstance(value, str) and 0 < len(value) <= 512 and not any(ord(c) < 32 for c in value)


def validate(node, executable=False):
    fields = {"version", "project", "node_role", "node_machine_id_sha256",
              "platform_machine_id_sha256", "ownership_record", "b02_source_commit", "review",
              "image_signature_record", "host_security_review_record", "host_packages_sha256",
              "packages", "denied_targets"}
    require(isinstance(node, dict) and set(node) == fields, "inventory fields mismatch")
    require(node["version"] == VERSION and node["project"] == "LuoJiaKaiYuan", "wrong project/version")
    require(node["node_role"] == "dedicated-execution", "dedicated execution node required")
    require(isinstance(node["packages"], dict) and set(node["packages"]) == set(PACKAGES), "package lock fields")
    review = node["review"]
    require(isinstance(review, dict) and set(review) == {"status", "reviewer", "record", "bundle_sha256"},
            "review fields")
    require(review["status"] in ("pending", "approved", "changes_requested"), "review status")
    targets = node["denied_targets"]
    require(isinstance(targets, list) and len(targets) == 5, "five denied target roles required")
    require(all(isinstance(t, dict) and set(t) == {"name", "address", "port"} for t in targets), "target fields")
    require(all(isinstance(t["name"], str) and isinstance(t["address"], str) for t in targets),
            "target name/address strings required")
    require({t["name"] for t in targets} == {"database", "management", "public", "metadata", "ipv6"},
            "target role coverage")
    for t in targets:
        try:
            ip = ipaddress.ip_address(t["address"])
        except (ValueError, TypeError):
            raise Refused("literal IP required") from None
        require(type(t["port"]) is int and 1 <= t["port"] <= 65535, "invalid port")
        require(not (ip.is_loopback or ip.is_unspecified or ip.is_multicast), "invalid probe target")
        if t["name"] == "ipv6":
            require(ip.version == 6, "IPv6 coverage required")
        if t["name"] == "metadata":
            require(str(ip) == "169.254.169.254" and t["port"] == 80, "metadata target fixed")
        if executable:
            require(not any(ip in ipaddress.ip_network(net) for net in
                            ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32")
                            if ip.version == ipaddress.ip_network(net).version), "replace documentation targets")
    if executable:
        for field in ("node_machine_id_sha256", "platform_machine_id_sha256"):
            require(hex64(node[field]), "node/platform identity required")
        require(node["node_machine_id_sha256"] != node["platform_machine_id_sha256"], "platform node refused")
        require(isinstance(node["b02_source_commit"], str) and
                re.fullmatch(r"[0-9a-f]{40}", node["b02_source_commit"]), "verified B02 SHA required")
        for field in ("ownership_record", "image_signature_record", "host_security_review_record"):
            require(text(node[field]), field + " required")
        require(hex64(node["host_packages_sha256"]), "full host package lock hash required")
        require(review["status"] == "approved" and text(review["reviewer"]) and text(review["record"])
                and hex64(review["bundle_sha256"]), "independent probe review required")
        require(all(text(v) and re.fullmatch(r"[A-Za-z0-9.+:~_-]+", v) for v in node["packages"].values()),
                "exact host package versions required")
    return node


def bundle_hash(root, node):
    # Review's own hash is excluded; all execution-relevant inventory is covered.
    material = {"inventory": {k: v for k, v in node.items() if k != "review"},
                "files": {name: digest(Path(root) / name) for name in BUNDLE}}
    return hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def qemu_command(mode):
    require(mode in MODES, "unknown probe mode")
    return ["/usr/bin/qemu-system-x86_64", "-no-user-config", "-nodefaults",
            "-machine", "q35,accel=kvm,usb=off,vmport=off,dump-guest-core=off,mem-merge=off",
            "-cpu", "host", "-smp", "2", "-m", "2048", "-nic", "none", "-display", "none",
            "-monitor", "none", "-serial", "stdio", "-no-reboot",
            "-sandbox", "on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny",
            "-drive", f"file={IMAGE},format=qcow2,if=virtio,snapshot=on",
            "-drive", f"file={ROOT}/seeds/{mode}.iso,format=raw,if=virtio,readonly=on",
            "-drive", "file=/scratch/data.raw,format=raw,if=virtio"]


def cloud_config(node, mode, probe_source, run_id):
    require(mode in MODES and re.fullmatch(r"[0-9a-f]{32}", run_id), "invalid probe identity")
    config = {"mode": mode, "run_id": run_id, "denied_targets": node["denied_targets"]}
    value = {"users": [], "disable_root": True, "ssh_pwauth": False,
             "allow_public_ssh_keys": False, "ssh_deletekeys": True,
             "package_update": False, "package_upgrade": False,
             "write_files": [
                 {"path": "/root/b04-probe.py", "permissions": "0700", "content": probe_source},
                 {"path": "/root/b04.json", "permissions": "0600", "content": json.dumps(config)}],
             "runcmd": [["/usr/bin/python3", "/root/b04-probe.py", "/root/b04.json"],
                        ["/sbin/poweroff"]]}
    # JSON is a YAML subset; values are data and never shell-interpolated.
    return "#cloud-config\n" + json.dumps(value, indent=2) + "\n"
