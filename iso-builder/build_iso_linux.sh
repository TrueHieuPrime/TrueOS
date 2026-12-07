#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$REPO_ROOT"
echo "=== [1/3] Building TrueEdu Linux Release Binaries ==="
cargo test --workspace
cargo build --release --workspace

mkdir -p iso-builder/prebuilt iso-builder/out
cp target/release/trueedu-exe-runner iso-builder/prebuilt/
cp target/release/trueedu-focus-guard iso-builder/prebuilt/
chmod +x iso-builder/prebuilt/trueedu-exe-runner iso-builder/prebuilt/trueedu-focus-guard

echo "=== [2/3] Running Debian Bookworm Live-Build Inside Docker ==="
docker run --privileged --rm \
    -v "$REPO_ROOT:/work" \
    debian:bookworm \
    bash /work/iso-builder/build_in_container.sh

echo "=== [3/3] Build Summary ==="
ls -lh iso-builder/out/
cat iso-builder/out/TrueEdu-OS-v1.0-amd64.iso.sha256
