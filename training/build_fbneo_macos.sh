#!/bin/bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
    echo "Usage: $0 QNEOGEO_CHECKOUT FBNEO_CHECKOUT [OUTPUT_DIRECTORY]" >&2
    exit 2
fi

if [[ "$(uname -s)" != Darwin ]]; then
    echo "This build script requires macOS." >&2
    exit 2
fi

script_dir=$(cd "$(dirname "$0")" && pwd -P)
qneogeo=$(cd "$1" && pwd -P)
fbneo=$(cd "$2" && pwd -P)
output=${3:-"$script_dir/../build/fbneo-native"}
mkdir -p "$output"
output=$(cd "$output" && pwd -P)
jobs=${FBNEO_BUILD_JOBS:-8}

qneogeo_commit=$(git -C "$qneogeo" rev-parse HEAD)
fbneo_commit=$(git -C "$fbneo" rev-parse HEAD)
fbneo_short=$(git -C "$fbneo" rev-parse --short "$fbneo_commit")
fbneo_date=$(git -C "$fbneo" show -s --format=%cd --date=format:%y%m%d "$fbneo_commit")
stage=$(mktemp -d "$output/.build.XXXXXX")
trap 'rm -rf "$stage"' EXIT

mkdir -p "$stage/qneogeo" "$stage/fbneo"
git -C "$qneogeo" archive "$qneogeo_commit" endian.h \
    gamememreadercore.cpp gamememreadercore.h kof98movedata.cpp kof98movedata.h \
    tools/fbneo_training.cpp tools/fbneo_training.h | tar -x -C "$stage/qneogeo"
git -C "$fbneo" archive "$fbneo_commit" | tar -x -C "$stage/fbneo"

patch -s -d "$stage/qneogeo" -p1 < "$script_dir/fbneo_posix.patch"
fbneo_src="$stage/fbneo/src"
libretro="$fbneo_src/burner/libretro"
clang++ -std=c++17 -O2 -dynamiclib -I"$libretro/libretro-common/include" \
    "$stage/qneogeo/tools/fbneo_training.cpp" "$stage/qneogeo/gamememreadercore.cpp" \
    "$stage/qneogeo/kof98movedata.cpp" -o "$stage/libfbneo_training.dylib"

# The upstream generated header lists every platform. Generate the table from
# the exact Neo Geo driver source before compiling the corresponding subset.
perl "$fbneo_src/dep/scripts/gamelist.pl" -o "$fbneo_src/dep/generated/driverlist.h" \
    "$fbneo_src/burn/drv/neogeo/d_neogeo.cpp" > "$stage/core-build.log" 2>&1
if ! make -C "$libretro" -j"$jobs" platform=osx SUBSET=neogeo \
    GIT_VERSION="$fbneo_short" GIT_DATE="$fbneo_date" >> "$stage/core-build.log" 2>&1; then
    cp "$stage/core-build.log" "$output/core-build.log"
    tail -40 "$output/core-build.log" >&2
    exit 1
fi

mv "$stage/libfbneo_training.dylib" "$output/libfbneo_training.dylib"
mv "$libretro/fbneo_neogeo_libretro.dylib" "$output/fbneo_neogeo_libretro.dylib"
mv "$stage/core-build.log" "$output/core-build.log"
(
    cd "$output"
    printf 'qneogeo %s\nfbneo %s\narchitecture %s\n' "$qneogeo_commit" "$fbneo_commit" "$(uname -m)"
    shasum -a 256 libfbneo_training.dylib fbneo_neogeo_libretro.dylib
) > "$output/provenance.txt"
cat "$output/provenance.txt"
printf 'Runtime %s/libfbneo_training.dylib\nCore %s/fbneo_neogeo_libretro.dylib\n' "$output" "$output"
