#!/bin/sh
# Platform-maintained T-B08 pre-receive adapter. Repository content is data only.
set -eu

ZERO=0000000000000000000000000000000000000000
SOCKET=${LJ_B08_SOCKET:-/run/luojia-b08/admission.sock}
MAX_UPDATES=128
MAX_BLOB=104857600
MAX_OBJECTS=50000
MAX_TOTAL=536870912

deny() {
  code=$1
  echo "LJ-B08: receive rejected ($code)" >&2
  exit 1
}

# Bound the entire hook, including stdin, fsck and object walks, not only curl.
if [ "${1-}" != --b08-bounded ]; then
  # BusyBox timeout signals only its direct child. Keep a waiting supervisor
  # outside a separate worker process group so timeout also kills Git children.
  if timeout -k 2 45 sh -c '
    exec 3<&0
    setsid sh "$@" <&3 &
    worker=$!
    exec 3<&-
    trap '\''kill -TERM "-$worker" 2>/dev/null || :
      sleep 1
      kill -KILL "-$worker" 2>/dev/null || :
      exit 124'\'' TERM HUP INT
    wait "$worker"
  ' b08-watchdog "$0" --b08-bounded; then exit 0; else
    status=$?
    case "$status" in 124|137) deny HOOK_TIMEOUT ;; *) exit "$status" ;; esac
  fi
fi

work=$(mktemp -d /tmp/luojia-b08-hook.XXXXXX) || deny TEMP_UNAVAILABLE
trap 'rm -rf "$work"' EXIT HUP INT TERM
head -c 1048577 >"$work/updates" || deny INPUT_READ
[ "$(wc -c <"$work/updates")" -le 1048576 ] || deny INPUT_LIMIT
[ -s "$work/updates" ] || deny EMPTY_BATCH

count=$(wc -l <"$work/updates" | tr -d ' ')
case "$count" in ''|*[!0-9]*) deny INPUT_FORMAT ;; esac
[ "$count" -le "$MAX_UPDATES" ] || deny UPDATE_LIMIT

for name in GITEA_REPO_ID GITEA_REPO_USER_NAME GITEA_REPO_NAME GITEA_PUSHER_ID GITEA_PUSHER_NAME; do
  eval "value=\${$name-}"
  [ -n "$value" ] || deny CONTEXT_MISSING
  case "$value" in *[!A-Za-z0-9_.-]*) deny CONTEXT_FORMAT ;; esac
done
case "$GITEA_REPO_ID:$GITEA_PUSHER_ID" in *[!0-9:]*) deny CONTEXT_FORMAT ;; esac

: >"$work/new-roots"
while IFS=' ' read -r old new ref extra; do
  [ -z "${extra-}" ] || deny INPUT_FORMAT
  [ "${#old}" -eq 40 ] && [ "${#new}" -eq 40 ] || deny OID_FORMAT
  case "$old$new" in *[!0-9a-f]*) deny OID_FORMAT ;; esac
  git check-ref-format "$ref" >/dev/null 2>&1 || deny REF_FORMAT
  if [ "$old" != "$ZERO" ]; then
    actual=$(git rev-parse --verify "$ref" 2>/dev/null) || deny OLD_REF_MISSING
    [ "$actual" = "$old" ] || deny OLD_REF_STALE
  fi
  if [ "$new" != "$ZERO" ]; then
    git cat-file -e "$new^{object}" 2>/dev/null || deny OBJECT_MISSING
    git fsck --strict --no-dangling "$new" >/dev/null 2>&1 || deny OBJECT_INTEGRITY
    printf '%s\n' "$new" >>"$work/new-roots"
  fi
done <"$work/updates"

: >"$work/new-objects"
if [ -s "$work/new-roots" ]; then
  while IFS= read -r root; do
    git rev-list --objects "$root" --not --all >>"$work/new-objects" 2>/dev/null || deny OBJECT_WALK
    printf '%s\n' "$root" >>"$work/new-objects"
  done <"$work/new-roots"
  awk '{print $1}' "$work/new-objects" | sort -u >"$work/sorted-objects"
  mv "$work/sorted-objects" "$work/new-objects"
fi

new_count=$(wc -l <"$work/new-objects" | tr -d ' ')
case "$new_count" in ''|*[!0-9]*) deny OBJECT_COUNT ;; esac
[ "$new_count" -le "$MAX_OBJECTS" ] || deny OBJECT_LIMIT

: >"$work/new-manifest"
if [ -s "$work/new-objects" ]; then
  git cat-file --batch-check='%(objectname) %(objecttype) %(objectsize)' <"$work/new-objects" >"$work/new-manifest" 2>/dev/null || deny OBJECT_METADATA
fi
total=0
while IFS=' ' read -r oid kind size extra; do
  [ -z "${extra-}" ] || deny OBJECT_METADATA
  case "$size" in ''|*[!0-9]*) deny OBJECT_METADATA ;; esac
  [ "$kind" != missing ] || deny OBJECT_MISSING
  if [ "$kind" = blob ] && [ "$size" -gt "$MAX_BLOB" ]; then deny BLOB_TOO_LARGE; fi
  total=$((total + size))
  [ "$total" -le "$MAX_TOTAL" ] || deny OBJECT_BYTES_LIMIT
done <"$work/new-manifest"

: >"$work/reachable-ids"
if [ -s "$work/new-roots" ]; then
  while IFS= read -r root; do
    git rev-list --objects "$root" >>"$work/reachable-ids" 2>/dev/null || deny REACHABILITY_WALK
    printf '%s\n' "$root" >>"$work/reachable-ids"
  done <"$work/new-roots"
  awk '{print $1}' "$work/reachable-ids" | sort -u >"$work/sorted-ids"
  mv "$work/sorted-ids" "$work/reachable-ids"
fi
: >"$work/reachable"
if [ -s "$work/reachable-ids" ]; then
  git cat-file --batch-check='%(objectname) %(objecttype) %(objectsize)' <"$work/reachable-ids" >"$work/reachable" 2>/dev/null || deny REACHABILITY_METADATA
fi

{
  printf 'version tb08-hook-request-v1\n'
  printf 'repo_id %s\n' "$GITEA_REPO_ID"
  printf 'repo_owner %s\n' "$GITEA_REPO_USER_NAME"
  printf 'repo_name %s\n' "$GITEA_REPO_NAME"
  printf 'pusher_id %s\n' "$GITEA_PUSHER_ID"
  printf 'pusher_name %s\n' "$GITEA_PUSHER_NAME"
  printf 'object_format sha1\n'
  printf 'updates %s\n' "$count"
  cat "$work/updates"
  printf 'reachable %s\n' "$(wc -l <"$work/reachable" | tr -d ' ')"
  cat "$work/reachable"
} >"$work/request"

[ -S "$SOCKET" ] || deny ADMISSION_UNAVAILABLE
if response=$(curl --silent --show-error --fail-with-body --max-time 20 \
  --unix-socket "$SOCKET" -H 'Content-Type: text/plain' \
  --data-binary @"$work/request" http://localhost/v1/admit 2>/dev/null); then :; else
  case "$response" in
    DENY\ *)
      code=${response#DENY }
      case "$code" in ''|*[!A-Z0-9_]*) deny ADMISSION_DENIED ;; esac
      deny "ADMISSION_$code" ;;
    *) deny ADMISSION_DENIED ;;
  esac
fi
case "$response" in
  ALLOW\ [0-9a-f][0-9a-f]*)
    digest=${response#ALLOW }
    [ "${#digest}" -eq 64 ] || deny ADMISSION_RESPONSE
    case "$digest" in *[!0-9a-f]*) deny ADMISSION_RESPONSE ;; esac
    ;;
  *) deny ADMISSION_RESPONSE ;;
esac
exit 0
