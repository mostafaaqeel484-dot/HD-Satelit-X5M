# SPDX-License-Identifier: GPL-2.0-only
# Binary module published in the upstream X5M OpenATV 8.0.1 feed.
# The upstream kernel-module package is pinned by URL and SHA-256; the GX1137
# OEM core object is not published in the source repository.
SUMMARY = "Pinned S905X5M GX1137 frontend module from the upstream X5M feed"
DESCRIPTION = "Installs the upstream gx1137_x5m.ko for Linux 5.15.196 only after vermagic and every modversion CRC are matched against this build's Module.symvers."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"

PV = "1.1.2"
PR = "r0"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "https://raw.githubusercontent.com/3bdlios/x5m-images/8d560b74e80256049cac4884e63e6a1eee89a204/feed-8.0.1/x5m/kernel-module-gx1137-x5m-5.15.196_1.1.2-r0_x5m.ipk;downloadfilename=kernel-module-gx1137-x5m.ipk;name=gx1137;unpack=0"
SRC_URI[gx1137.sha256sum] = "56e23f1529f9204308bd2c7843d34f57d9c54c49e4f8355d9456110cb126bcdf"

COMPATIBLE_MACHINE = "^hdsx5m$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

DEPENDS += "virtual/kernel binutils-native zstd-native kmod-native"
inherit module

# The source artifact is an IPK containing a single kernel module. Do not ask
# BitBake's generic unpacker to treat the package as a source archive.
S = "${UNPACKDIR}"
SRC_URI += "file://x5m-tuner"
do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    set -eu
    install -d "${B}"
    ipk="${DL_DIR}/kernel-module-gx1137-x5m.ipk"
    data_tar="${B}/gx1137-data.tar"
    module="${B}/gx1137_x5m.ko"
    symvers="${STAGING_KERNEL_BUILDDIR}/Module.symvers"

    [ -s "$ipk" ] || bbfatal "GX1137: pinned IPK download is missing"
    [ -s "$symvers" ] || bbfatal "GX1137: kernel Module.symvers is missing; refusing an unchecked prebuilt module"

    ${AR} p "$ipk" data.tar.zst > "${B}/gx1137-data.tar.zst"
    ${STAGING_BINDIR_NATIVE}/zstd -q -d -c "${B}/gx1137-data.tar.zst" > "$data_tar"

    member=$(tar -tf "$data_tar" | grep -E '(^|/)lib/modules/5\.15\.196/extra/gx1137/gx1137_x5m\.ko$' || true)
    [ "$(printf '%s\n' "$member" | sed '/^$/d' | wc -l)" -eq 1 ] || \
        bbfatal "GX1137: expected exactly one 5.15.196 gx1137_x5m.ko in the pinned IPK"
    tar -xOf "$data_tar" "$member" > "$module"
    [ -s "$module" ] || bbfatal "GX1137: extracted module is empty"

    # Use kmod's modinfo parser first. It understands kernel module metadata
    # directly and avoids relying on readelf's human-readable section formatting.
    # Keep readelf as a strict fallback for native kmod builds without modinfo.
    vermagic=""
    if [ -x "${STAGING_BINDIR_NATIVE}/modinfo" ]; then
        vermagic=$(${STAGING_BINDIR_NATIVE}/modinfo -F vermagic "$module" 2>/dev/null | head -n 1 | tr -d '\r' || true)
    fi
    if [ -z "$vermagic" ]; then
        vermagic=$(${STAGING_BINDIR_NATIVE}/readelf --wide --string-dump=.modinfo "$module" 2>/dev/null | \
            sed -n 's/.*vermagic=//p' | head -n 1 | tr -d '\r' || true)
    fi
    [ "$vermagic" = "5.15.196 SMP preempt mod_unload modversions aarch64" ] || \
        bbfatal "GX1137: unexpected vermagic '$vermagic'; module metadata is missing or does not match kernel 5.15.196"

    # Compare the module's symbol CRCs to the exact kernel build. A matching
    # vermagic string alone is not enough when CONFIG_MODVERSIONS is enabled.
    python3 - "$module" "$symvers" "${STAGING_BINDIR_NATIVE}/modprobe" <<'PY'
import subprocess
import sys

module, symvers_path, modprobe = sys.argv[1:]
expected = {}
with open(symvers_path, encoding="utf-8") as stream:
    for line in stream:
        fields = line.split()
        if len(fields) >= 2:
            expected[fields[1]] = fields[0].lower()

raw = subprocess.check_output(
    [modprobe, "--dump-modversions", module],
    text=True,
    stderr=subprocess.STDOUT,
)
found = []
mismatches = []
for line in raw.splitlines():
    fields = line.split()
    if len(fields) != 2:
        continue
    crc, symbol = fields
    found.append(symbol)
    wanted = expected.get(symbol)
    if wanted is None or wanted.lower() != crc.lower():
        mismatches.append((symbol, crc, wanted or "missing"))

if not found:
    raise SystemExit("GX1137: module has no readable CONFIG_MODVERSIONS entries")
if mismatches:
    details = "; ".join("%s module=%s kernel=%s" % item for item in mismatches[:12])
    raise SystemExit("GX1137: kernel ABI CRC mismatch: " + details)
print("GX1137 ABI CRCs matched for %d imported symbols" % len(found))
PY

    install -D -m 0644 "$module" \
        "${D}${nonarch_base_libdir}/modules/${KERNEL_VERSION}/extra/gx1137/gx1137_x5m.ko"
    # Manual/diagnostic entry point only. It is not registered in rcS until the
    # exact receiver DTB has been verified; it checks the real FE ioctl before
    # loading x5m_nim and configuring the demux path.
    install -D -m 0755 ${WORKDIR}/x5m-tuner "${D}${sbindir}/x5m-tuner"
}

# Keep the requested recipe name as a small meta-package; kernel-module-split
# owns the actual .ko subpackage and its depmod integration.
ALLOW_EMPTY:${PN} = "1"
RDEPENDS:${PN} = "kernel-module-gx1137-x5m-${KERNEL_VERSION} python3-core"
FILES:${PN} += "${sbindir}/x5m-tuner"
