#!/bin/sh
# Exécuter sur un PC Linux avec Rust et .NET 10.
set -eu
cd "$(dirname "$0")"
arch=${1:-arm64}
case "$arch" in
    arm64)
        target=aarch64-unknown-linux-gnu
        export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc
        ;;
    armhf)
        target=armv7-unknown-linux-gnueabihf
        export CARGO_TARGET_ARMV7_UNKNOWN_LINUX_GNUEABIHF_LINKER=arm-linux-gnueabihf-gcc
        ;;
    *) echo 'Usage : sh build-kit.sh arm64|armhf' >&2; exit 1 ;;
esac
python3 generate_scene.py --check
cargo test --locked
cargo build --release --locked --target "$target"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
kit="$stage/scanner-pi"
mkdir -p "$kit/bin/$arch"
cp "${CARGO_TARGET_DIR:-target}/$target/release/scanner-pi" "$kit/bin/$arch/"
cp install.sh scanner-pi.env scanner-pi.service "$kit/"
cp calibrate.py ../reconstruction/metric.py "$kit/"
dotnet publish ui/Vela.csproj -c Release -o "$stage/site"
cp -R "$stage/site/wwwroot" "$kit/"
test -s "$kit/wwwroot/index.html"
test -s "$kit/wwwroot/scanner.bin"
test -s "$kit/wwwroot/vela-targets-a4.pdf"
test -s "$kit/wwwroot/vela-check-cube-50mm.stl"
tar -czf "scanner-pi-$arch.tar.gz" -C "$stage" scanner-pi
echo "Archive créée dans scanner-pi-$arch.tar.gz."
