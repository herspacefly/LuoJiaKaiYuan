#!/bin/sh
set -eu

if [ "$#" -ne 4 ]; then
    echo "Usage: sh run.sh RELEASE_DIR INSTANCE_DIR IMAGE EDGE_NETWORK" >&2
    exit 2
fi

release=$1
instance=$2
image=$3
network=$4
config="$instance/config/runtime.env"
data="$instance/state"

test -r "$config"
test -d "$data"
test -f "$release/services/awards/static/dist/scene.js"
test -f "$release/services/awards/static/dist/THREE-LICENSE.txt"

docker run --rm --network none --read-only --user 18095:18095 --cap-drop ALL \
    --security-opt no-new-privileges --env-file "$config" -e PYTHONDONTWRITEBYTECODE=1 \
    -v "$release:/srv/awards:ro" -v "$data:/data" -w /srv/awards \
    --entrypoint flask "$image" -A 'services.awards.app:create_app()' init-db

docker run -d --name luojia-awards --restart unless-stopped \
    --network "$network" --network-alias awards --read-only \
    --tmpfs /tmp:rw,nosuid,nodev,noexec,size=32m --user 18095:18095 \
    --cap-drop ALL --security-opt no-new-privileges --pids-limit 100 --memory 220m --cpus 1 \
    --env-file "$config" -e PYTHONDONTWRITEBYTECODE=1 -e XDG_RUNTIME_DIR=/tmp \
    -v "$release:/srv/awards:ro" -v "$data:/data" -w /srv/awards --entrypoint gunicorn "$image" \
    --worker-tmp-dir /tmp --bind 0.0.0.0:8095 --workers 2 --threads 4 'services.awards.app:create_app()'
