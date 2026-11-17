#!/usr/bin/env python3
"""T-B06 split backup bundle and fail-closed blank restore tool.

This tool never executes repository content.  ``pack`` consumes a trusted,
already quiesced snapshot tree; ``restore`` only materializes it into a target
prepared by this tool and leaves every writer locked.  Live Compose collection
is deliberately performed by the separately reviewed platform adapter.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import stat
import tarfile
import tempfile
from typing import Any, Iterable


VERSION = "tb06-bundle-v2"
TARGET_VERSION = "tb06-blank-target-v1"
LOCK_VERSION = "tb06-restore-lock-v1"
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(RuntimeError):
    """A safety or integrity precondition was not satisfied."""


def canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode()


def write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def parse_utc(value: str) -> dt.datetime:
    try:
        stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise Refused("invalid UTC timestamp") from exc
    if stamp.tzinfo is None:
        raise Refused("timestamp must include timezone")
    return stamp.astimezone(dt.timezone.utc)


def safe_relative(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if (not value or path.is_absolute() or ".." in path.parts or "." in path.parts
            or "\\" in value or value.startswith("/") or "\x00" in value):
        raise Refused(f"unsafe archive path: {value!r}")
    return path


def ensure_private_directory(path: Path, *, empty: bool = False) -> None:
    if path.is_symlink() or not path.is_dir():
        raise Refused(f"not a real directory: {path}")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise Refused(f"directory must not be group/world accessible: {path}")
    if empty and any(path.iterdir()):
        raise Refused(f"directory must be empty: {path}")


def iter_tree(root: Path) -> Iterable[tuple[str, Path]]:
    ensure_private_directory(root)
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix()):
        relative = path.relative_to(root).as_posix()
        safe_relative(relative)
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise Refused(f"symlinks are forbidden in backup input: {relative}")
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode):
            raise Refused(f"non-regular backup input: {relative}")
        yield relative, path


def archive_tree(root: Path) -> Iterable[tuple[str, Path, str, str | None]]:
    """Yield regular files and contained relative symlinks for volume snapshots."""
    ensure_private_directory(root)
    root_real = root.resolve()
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix()):
        relative = path.relative_to(root).as_posix()
        safe_relative(relative)
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            yield relative, path, "directory", None
            continue
        if stat.S_ISREG(info.st_mode):
            yield relative, path, "file", None
            continue
        if stat.S_ISLNK(info.st_mode):
            target = os.readlink(path)
            target_path = PurePosixPath(target)
            if target_path.is_absolute() or ".." in target_path.parts or "\\" in target:
                raise Refused(f"escaping symlink in backup input: {relative}")
            resolved = (path.parent / target).resolve(strict=False)
            if resolved != root_real and root_real not in resolved.parents:
                raise Refused(f"escaping symlink in backup input: {relative}")
            yield relative, path, "symlink", target
            continue
        raise Refused(f"non-regular backup input: {relative}")


def validate_entry_topology(entries: list[dict[str, Any]]) -> None:
    paths = {entry.get("path") for entry in entries}
    if None in paths or len(paths) != len(entries):
        raise Refused("duplicate or invalid manifest path")
    non_directories = {entry["path"] for entry in entries if entry.get("kind", "file") != "directory"}
    for entry in entries:
        path = safe_relative(entry["path"])
        if any(PurePosixPath(*path.parts[:index]).as_posix() in non_directories
               for index in range(1, len(path.parts))):
            raise Refused("manifest entry descends through a non-directory")


def tree_manifest(root: Path, classification: str) -> list[dict[str, Any]]:
    entries = []
    for relative, path, kind, target in archive_tree(root):
        payload = target.encode() if target is not None else None
        entries.append({
            "path": relative,
            "kind": kind,
            "size": path.stat().st_size if kind == "file" else 0,
            "sha256": sha256(path) if kind == "file" else hashlib.sha256(payload or b"").hexdigest(),
            "mode": "0777" if kind == "symlink" else format(stat.S_IMODE(path.stat().st_mode), "04o"),
            "classification": classification,
            **({"target": target} if target is not None else {}),
        })
    validate_entry_topology(entries)
    return entries


def create_tar(root: Path, destination: Path, entries: list[dict[str, Any]]) -> None:
    with destination.open("xb") as raw:
        os.chmod(destination, 0o600)
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as archive:
                for entry in entries:
                    source = root.joinpath(*PurePosixPath(entry["path"]).parts)
                    info = tarfile.TarInfo(entry["path"])
                    info.size = entry["size"]
                    info.mode = int(entry["mode"], 8) & 0o777
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    info.mtime = 0
                    if entry.get("kind") == "directory":
                        info.type = tarfile.DIRTYPE
                        info.size = 0
                        archive.addfile(info)
                    elif entry.get("kind", "file") == "symlink":
                        info.type = tarfile.SYMTYPE
                        info.linkname = entry["target"]
                        info.size = 0
                        archive.addfile(info)
                    else:
                        with source.open("rb") as stream:
                            archive.addfile(info, stream)


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise Refused(f"invalid JSON: {path.name}") from exc
    if not isinstance(value, dict):
        raise Refused(f"JSON object required: {path.name}")
    return value


def validate_maintenance(receipt: dict[str, Any], policy: dict[str, Any],
                         *, now: dt.datetime | None = None) -> None:
    required = {"version", "checkpoint_id", "issued_at", "source_project",
                "writers", "in_flight_transactions", "residue", "evidence"}
    if set(receipt) != required or receipt["version"] != "tb06-maintenance-v1":
        raise Refused("maintenance receipt schema/version mismatch")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{7,127}", receipt["checkpoint_id"]):
        raise Refused("invalid checkpoint id")
    age = (now or utc_now()) - parse_utc(receipt["issued_at"])
    if age.total_seconds() < -60 or age.total_seconds() > policy["maintenance_receipt_max_age_seconds"]:
        raise Refused("maintenance receipt is future-dated or stale")
    expected_writers = set(policy["required_closed_or_paused_writers"])
    if set(receipt["writers"]) != expected_writers:
        raise Refused("writer inventory is incomplete or unexpected")
    allowed = {"paused", "closed", "not_deployed"}
    if any(value not in allowed for value in receipt["writers"].values()):
        raise Refused("every writer must be paused, closed, or demonstrably absent")
    if receipt["in_flight_transactions"] != 0:
        raise Refused("in-flight transactions remain")
    expected_residue = set(policy["required_zero_residue"])
    if set(receipt["residue"]) != expected_residue:
        raise Refused("residue inventory is incomplete or unexpected")
    if any(receipt["residue"][name] not in (0, []) for name in expected_residue):
        raise Refused("job/lease residue remains")
    evidence = receipt["evidence"]
    if (not isinstance(evidence, list) or not evidence
            or any(not isinstance(item, dict) or set(item) != {"check", "result"}
                   or item["result"] != "PASS" for item in evidence)):
        raise Refused("maintenance receipt needs explicit PASS evidence")


def validate_policy(policy: dict[str, Any]) -> None:
    if policy.get("version") != "tb06-backup-policy-v1":
        raise Refused("unsupported policy version")
    if policy.get("rpo_seconds") != 86400 or policy.get("rto_seconds") != 7200:
        raise Refused("review required before changing RPO/RTO targets")
    if set(policy.get("databases", [])) != {"gitea", "integration"}:
        raise Refused("both platform databases must be covered")
    if policy.get("restore_defaults") != {
        "writers_enabled": False,
        "queue_enabled": False,
        "runner_enabled": False,
        "scanner_callbacks_enabled": False,
        "external_egress_enabled": False,
    }:
        raise Refused("restore must remain fail closed")


def pack(snapshot: Path, output: Path, policy_path: Path) -> dict[str, Any]:
    ensure_private_directory(snapshot)
    if output.exists() or output.is_symlink():
        raise Refused("output must not already exist")
    policy = load_json(policy_path)
    validate_policy(policy)
    receipt = load_json(snapshot / "maintenance-receipt.json")
    validate_maintenance(receipt, policy)
    public_root, secret_root = snapshot / "public", snapshot / "secrets"
    public_entries = tree_manifest(public_root, "platform-data")
    secret_entries = tree_manifest(secret_root, "secret-material")
    required = {f"postgres/{name}.dump" for name in policy["databases"]}
    if not required.issubset({entry["path"] for entry in public_entries}):
        raise Refused("logical database dumps are incomplete")
    if not public_entries or not secret_entries:
        raise Refused("both data and secret material are required")

    output.mkdir(mode=0o700)
    data_archive = output / "platform-data.tar.gz"
    secret_archive = output / "platform-secrets.tar.gz"
    create_tar(public_root, data_archive, public_entries)
    create_tar(secret_root, secret_archive, secret_entries)
    checkpoint = receipt["checkpoint_id"]
    receipt_copy = output / "maintenance-receipt.json"
    write_private(receipt_copy, canonical(receipt))
    index = {
        "version": VERSION,
        "checkpoint_id": checkpoint,
        "created_at": utc_now().isoformat().replace("+00:00", "Z"),
        "source_project": receipt["source_project"],
        "scope": policy["scope"],
        "targets": {"rpo_seconds": policy["rpo_seconds"], "rto_seconds": policy["rto_seconds"]},
        "archives": {
            "platform-data.tar.gz": {"sha256": sha256(data_archive), "entries": public_entries},
            "platform-secrets.tar.gz": {"sha256": sha256(secret_archive), "entries": secret_entries,
                                         "distribution": "separate-protected-channel"},
        },
        "excluded_categories": policy["excluded_categories"],
        "restore_defaults": policy["restore_defaults"],
        "maintenance_receipt_sha256": sha256(receipt_copy),
    }
    write_private(output / "backup-index.json", canonical(index))
    verify_bundle(output, policy_path)
    return index


def archive_entries(archive_path: Path, expected: list[dict[str, Any]]) -> None:
    validate_entry_topology(expected)
    expected_by_path = {entry["path"]: entry for entry in expected}
    seen: set[str] = set()
    with tarfile.open(archive_path, mode="r:gz") as archive:
        for member in archive:
            relative = safe_relative(member.name).as_posix()
            if relative in seen or relative not in expected_by_path:
                raise Refused("archive contains duplicate or unlisted member")
            description = expected_by_path[relative]
            kind = description.get("kind", "file")
            if kind == "directory":
                if not member.isdir() or member.size != 0:
                    raise Refused("archive directory mismatch")
                seen.add(relative)
                continue
            if kind == "symlink":
                if not member.issym() or member.islnk() or member.linkname != description.get("target"):
                    raise Refused("archive symlink mismatch")
                if hashlib.sha256(member.linkname.encode()).hexdigest() != description["sha256"]:
                    raise Refused("archive symlink digest mismatch")
                seen.add(relative)
                continue
            if kind != "file" or not member.isfile() or member.issym() or member.islnk():
                raise Refused("archive members must be listed files or contained symlinks")
            if member.size != description["size"]:
                raise Refused("archive entry size mismatch")
            stream = archive.extractfile(member)
            if stream is None:
                raise Refused("archive member cannot be read")
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            if digest.hexdigest() != expected_by_path[relative]["sha256"]:
                raise Refused("archive entry digest mismatch")
            seen.add(relative)
    if seen != set(expected_by_path):
        raise Refused("archive member inventory mismatch")


def verify_bundle(bundle: Path, policy_path: Path) -> dict[str, Any]:
    ensure_private_directory(bundle)
    policy = load_json(policy_path)
    validate_policy(policy)
    index = load_json(bundle / "backup-index.json")
    if index.get("version") != VERSION or index.get("scope") != policy["scope"]:
        raise Refused("backup index version/scope mismatch")
    if index.get("restore_defaults") != policy["restore_defaults"]:
        raise Refused("backup restore defaults are not fail closed")
    if set(index.get("archives", {})) != {"platform-data.tar.gz", "platform-secrets.tar.gz"}:
        raise Refused("split archive inventory mismatch")
    receipt_path = bundle / "maintenance-receipt.json"
    if sha256(receipt_path) != index.get("maintenance_receipt_sha256"):
        raise Refused("maintenance receipt digest mismatch")
    receipt = load_json(receipt_path)
    validate_maintenance(receipt, policy, now=parse_utc(index["created_at"]))
    if receipt["checkpoint_id"] != index.get("checkpoint_id"):
        raise Refused("checkpoint binding mismatch")
    for name, description in index["archives"].items():
        archive_path = bundle / name
        if archive_path.is_symlink() or not archive_path.is_file():
            raise Refused("missing archive")
        if sha256(archive_path) != description.get("sha256"):
            raise Refused("archive digest mismatch")
        archive_entries(archive_path, description.get("entries", []))
    return index


def prepare_target(target: Path) -> str:
    if not target.is_absolute():
        raise Refused("blank target must be an absolute path")
    ensure_private_directory(target, empty=True)
    target_id = "tb06-target-" + secrets.token_hex(16)
    marker = {"version": TARGET_VERSION, "target_id": target_id,
              "created_at": utc_now().isoformat().replace("+00:00", "Z")}
    write_private(target / "TB06_BLANK_TARGET.json", canonical(marker))
    return target_id


def extract_archive(archive_path: Path, entries: list[dict[str, Any]], destination: Path,
                    *, secret: bool) -> None:
    destination.mkdir(mode=0o700)
    validate_entry_topology(entries)
    expected = {entry["path"]: entry for entry in entries}
    with tarfile.open(archive_path, mode="r:gz") as archive:
        for member in archive:
            relative = safe_relative(member.name).as_posix()
            if relative not in expected:
                raise Refused("unlisted or unsafe restore member")
            output = destination.joinpath(*PurePosixPath(relative).parts)
            output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if output.exists() or output.is_symlink():
                raise Refused("restore refuses overwrite")
            description = expected[relative]
            if description.get("kind") == "directory":
                if not member.isdir():
                    raise Refused("restore directory mismatch")
                # Private traversal also protects files whose original read and
                # execute bits must survive (notably the exact B08 0555 hooks).
                output.mkdir(mode=0o700)
                continue
            if description.get("kind", "file") == "symlink":
                if not member.issym() or member.linkname != description.get("target"):
                    raise Refused("restore symlink mismatch")
                target = PurePosixPath(member.linkname)
                if target.is_absolute() or ".." in target.parts or "\\" in member.linkname:
                    raise Refused("restore symlink escapes target")
                resolved = (output.parent / member.linkname).resolve(strict=False)
                destination_real = destination.resolve()
                if resolved != destination_real and destination_real not in resolved.parents:
                    raise Refused("restore symlink escapes target")
                os.symlink(member.linkname, output)
                continue
            if not member.isfile():
                raise Refused("restore member is not a regular file")
            stream = archive.extractfile(member)
            if stream is None:
                raise Refused("restore member cannot be read")
            fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                         0o600 if secret else (int(description["mode"], 8) & 0o777))
            digest = hashlib.sha256()
            with os.fdopen(fd, "wb") as writer:
                os.fchmod(writer.fileno(), 0o600 if secret else int(description["mode"], 8) & 0o777)
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
                    writer.write(chunk)
            if digest.hexdigest() != description["sha256"]:
                raise Refused("restored file digest mismatch")


def restore(bundle: Path, policy_path: Path, target: Path, target_id: str) -> dict[str, Any]:
    if not target.is_absolute():
        raise Refused("restore target must be an absolute path")
    index = verify_bundle(bundle, policy_path)
    ensure_private_directory(target)
    children = {item.name for item in target.iterdir()}
    if children != {"TB06_BLANK_TARGET.json"}:
        raise Refused("restore target is no longer blank")
    marker = load_json(target / "TB06_BLANK_TARGET.json")
    if marker != {"version": TARGET_VERSION, "target_id": target_id,
                  "created_at": marker.get("created_at")}:
        raise Refused("blank target id/version mismatch")
    if (utc_now() - parse_utc(marker["created_at"])).total_seconds() > 3600:
        raise Refused("blank target authorization expired")
    restored = target / "restored"
    restored.mkdir(mode=0o700)
    extract_archive(bundle / "platform-data.tar.gz",
                    index["archives"]["platform-data.tar.gz"]["entries"],
                    restored / "public", secret=False)
    extract_archive(bundle / "platform-secrets.tar.gz",
                    index["archives"]["platform-secrets.tar.gz"]["entries"],
                    restored / "secrets", secret=True)
    lock = {
        "version": LOCK_VERSION,
        "target_id": target_id,
        "checkpoint_id": index["checkpoint_id"],
        "restored_at": utc_now().isoformat().replace("+00:00", "Z"),
        "controls": index["restore_defaults"],
        "required_before_open": [
            "restore databases and named volumes into an isolated project",
            "invalidate sessions and one-time identities; pause workers and close old leases",
            "verify SHA/tag/ACL/PR/Issue/attachment inventory and restart persistence",
            "repeat B08 receive protection and SC-09",
            "record measured RPO/RTO and independent review"
        ],
    }
    write_private(target / "RESTORE_LOCKED.json", canonical(lock))
    return lock


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path,
                        default=Path(__file__).resolve().parents[1] / "infra/platform/b06-policy.json")
    sub = parser.add_subparsers(dest="command", required=True)
    pack_parser = sub.add_parser("pack", help="create split archives from a quiesced snapshot")
    pack_parser.add_argument("--snapshot", type=Path, required=True)
    pack_parser.add_argument("--output", type=Path, required=True)
    verify_parser = sub.add_parser("verify", help="read back and verify every archive member")
    verify_parser.add_argument("--bundle", type=Path, required=True)
    prepare_parser = sub.add_parser("prepare-target", help="mark an empty absolute restore target")
    prepare_parser.add_argument("--target", type=Path, required=True)
    restore_parser = sub.add_parser("restore", help="restore into a marked blank target, still locked")
    restore_parser.add_argument("--bundle", type=Path, required=True)
    restore_parser.add_argument("--target", type=Path, required=True)
    restore_parser.add_argument("--target-id", required=True)
    args = parser.parse_args()
    try:
        if args.command == "pack":
            result = pack(args.snapshot.resolve(), args.output.resolve(), args.policy.resolve())
            print(json.dumps({"result": "PASS", "checkpoint_id": result["checkpoint_id"]}, sort_keys=True))
        elif args.command == "verify":
            result = verify_bundle(args.bundle.resolve(), args.policy.resolve())
            print(json.dumps({"result": "PASS", "checkpoint_id": result["checkpoint_id"]}, sort_keys=True))
        elif args.command == "prepare-target":
            print(json.dumps({"result": "PASS", "target_id": prepare_target(args.target)}, sort_keys=True))
        else:
            result = restore(args.bundle.resolve(), args.policy.resolve(), args.target, args.target_id)
            print(json.dumps({"result": "PASS", "checkpoint_id": result["checkpoint_id"],
                              "writers_enabled": False}, sort_keys=True))
    except Refused as exc:
        print(json.dumps({"result": "REFUSED", "error": str(exc)}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
