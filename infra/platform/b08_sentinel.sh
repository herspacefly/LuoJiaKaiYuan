#!/bin/sh
# A second platform-maintained hook makes a missing/drifted main adapter fail closed.
set -eu
HOOK_DIR=${GIT_DIR:-.}/hooks/pre-receive.d
EXPECTED=${LJ_B08_HOOK_SHA256:-__B08_HOOK_SHA256__}
target=$HOOK_DIR/50-luojia-b08-receive
[ -f "$target" ] && [ -x "$target" ] || {
  echo 'LJ-B08: receive rejected (POLICY_HOOK_MISSING)' >&2
  exit 1
}
actual=$(sha256sum "$target" 2>/dev/null | awk '{print $1}') || exit 1
[ "$actual" = "$EXPECTED" ] || {
  echo 'LJ-B08: receive rejected (POLICY_HOOK_DRIFT)' >&2
  exit 1
}
exit 0
