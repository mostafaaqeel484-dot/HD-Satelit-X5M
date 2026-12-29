# SPDX-License-Identifier: GPL-2.0-only
# X5M SC2 CA bridge for the public x5m_seckey kernel module.
SUMMARY = "X5M SC2 hardware conditional-access bridge for softcams"
DESCRIPTION = "Accepts the null ECM PID used by BISS/constant-CW systems and maps the legacy softcam ioctl interface to the S905X5M SC2 CA API."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "file://ca-sc2.c file://x5m-ca"
S = "${UNPACKDIR}"

COMPATIBLE_MACHINE = "^hdsx5m$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_compile() {
    ${CC} ${CFLAGS} ${LDFLAGS} -shared -fPIC -o libx5m-ca-sc2.so ${S}/ca-sc2.c
}

do_install() {
    install -d ${D}${libdir}/x5m/ca ${D}${sysconfdir}/init.d ${D}${sysconfdir}/rcS.d
    install -m 0755 libx5m-ca-sc2.so ${D}${libdir}/x5m/ca/
    install -m 0755 ${S}/x5m-ca ${D}${sysconfdir}/init.d/x5m-ca
    ln -s ../init.d/x5m-ca ${D}${sysconfdir}/rcS.d/S39x5m-ca
}

FILES:${PN} = "${libdir}/x5m/ca ${sysconfdir}/init.d/x5m-ca ${sysconfdir}/rcS.d/S39x5m-ca"
INSANE_SKIP:${PN} += "ldflags"
RDEPENDS:${PN} = "x5m-open-kmods"
