#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    echo "Usage: sh $0 UPSTREAM_SOURCE_TAR_GZ UPSTREAM_LINUX_AMD64_BINARY OUTPUT_BINARY" >&2
    exit 2
fi

verify_sha256() {
    actual=$(sha256sum -- "$1")
    if [ "${actual%% *}" != "$2" ]; then
        echo "Upstream checksum mismatch: $1" >&2
        exit 1
    fi
}

source_archive=$(realpath -- "$1")
upstream_binary=$(realpath -- "$2")
output=$(realpath -m -- "$3")
build_files=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
verify_sha256 "$source_archive" c2060e8ccf89c07764f834d2e96a3fdbd3d2f203cd49b99415ab1fd827192e56
verify_sha256 "$upstream_binary" 5f834e8f04986f3b9206cf14743b5a6e6996ceddc238dac6409866ebda2a0686

build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT
tar -xzf "$source_archive" -C "$build_dir"
mkdir "$build_dir/upstream-assets"
"$upstream_binary" embedded extract --destination "$build_dir/upstream-assets" 'public/assets/**' > /dev/null
cd "$build_dir/gitea-28.3.0"
cp -a "$build_dir/upstream-assets/public/assets/." public/assets/
patch -p1 --fuzz=0 --batch < "$build_files/gitea-28.3.0.patch"

export GOFLAGS="-mod=readonly"
build_tags='bindata timetzdata luojia_first_party_oauth'
make GITHUB_REF_TYPE=tag GITHUB_REF_NAME=v28.3.0 GITEA_VERSION=28.3.0 \
    TAGS="$build_tags" CGO_ENABLED=0 EXTRA_GOFLAGS='-trimpath -buildvcs=false' backend
GITEA_TEST_DATABASE=sqlite CGO_ENABLED=0 go test -count=1 -tags "$build_tags" \
    -run '^TestLuoJiaFirstPartyOAuth$' ./tests/integration
install -m 0755 gitea "$output"
sha256sum -- "$output"
