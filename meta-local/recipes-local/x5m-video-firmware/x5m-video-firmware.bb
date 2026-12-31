# SPDX-License-Identifier: CLOSED
SUMMARY = "Pinned S905X5M TEE video decoder firmware"
DESCRIPTION = "Installs only the six S905X5M video-TEE files whose SHA-256 values are pinned by the X5M loader."
LICENSE = "CLOSED"
PV = "1.0"
PR = "r0"
FILESEXTRAPATHS:prepend := "${THISDIR}/../../../boot:"
SRC_URI = "file://x5m-video.tgz;unpack=0 file://x5m-video-assets.py"
S = "${UNPACKDIR}"
COMPATIBLE_MACHINE = "^hdsx5m$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
do_configure[noexec] = "1"
do_compile[noexec] = "1"
do_install() {
    python3 ${S}/x5m-video-assets.py extract-video ${S}/x5m-video.tgz ${D}${libdir}/x5m/tee
}
FILES:${PN} = "${libdir}/x5m/tee"
