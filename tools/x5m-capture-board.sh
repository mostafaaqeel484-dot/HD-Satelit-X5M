#!/bin/sh
# Read-only X5M board/DTB capture for the USB image port.
# Writes only beneath the requested output directory (default: /tmp).
set -eu
umask 077

out=${1:-/tmp/x5m-board-capture}
case "$out" in
  /tmp/*|/media/*) ;;
  *) echo "Refusing output outside /tmp or /media" >&2; exit 2 ;;
esac
mkdir -p "$out"

if [ -r /sys/firmware/fdt ]; then
    cp /sys/firmware/fdt "$out/dtb.img"
elif [ -d /sys/firmware/devicetree/base ] && command -v dtc >/dev/null 2>&1; then
    dtc -I fs -O dtb -o "$out/dtb.img" /sys/firmware/devicetree/base
else
    echo "No live flattened DTB or dtc found; cannot safely identify this board." >&2
    exit 1
fi

uname -a > "$out/uname.txt"
cat /proc/cmdline > "$out/cmdline.txt"
cat /proc/cpuinfo > "$out/cpuinfo.txt"
if [ -r /proc/device-tree/model ]; then
    tr '\000' '\n' < /proc/device-tree/model > "$out/model.txt"
fi
if [ -r /proc/device-tree/compatible ]; then
    tr '\000' '\n' < /proc/device-tree/compatible > "$out/compatible.txt"
fi
if command -v lsmod >/dev/null 2>&1; then lsmod > "$out/lsmod.txt"; fi
if command -v modinfo >/dev/null 2>&1; then
    modinfo gx1137_x5m > "$out/gx1137-modinfo.txt" 2>&1 || true
    modinfo x5m_nim > "$out/x5m-nim-modinfo.txt" 2>&1 || true
fi
if [ -d /dev/dvb/adapter0 ]; then
    ls -l /dev/dvb/adapter0 > "$out/dvb-adapter0.txt" 2>&1 || true
fi
if command -v dmesg >/dev/null 2>&1; then
    dmesg > "$out/dmesg.txt" 2>&1 || true
fi
if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$out/dtb.img" > "$out/dtb.sha256"
fi

archive="${out%/}.tar.gz"
tar -czf "$archive" -C "$out" .
echo "Board capture created: $archive"
if command -v sha256sum >/dev/null 2>&1; then
    echo "DTB SHA256: $(sha256sum "$out/dtb.img" | awk '{print $1}')"
fi
echo "This script only reads the live device tree and system metadata; it does not write eMMC or change boot settings."
