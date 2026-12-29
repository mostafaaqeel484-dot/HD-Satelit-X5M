# SPDX-License-Identifier: GPL-3.0-only
# Original X5M front-panel controller and Enigma2 display plugin.
SUMMARY = "S905X5M front-panel display and Enigma2 channel-name plugin"
DESCRIPTION = "Reads the receiver's own Android front-panel GPIO configuration and passes the controller/pins to x5m_display. Adds the Enigma2 front display plugin."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "file://x5m-frontpanel file://frontpanel.py file://X5MFrontDisplay/"
S = "${UNPACKDIR}"

COMPATIBLE_MACHINE = "^hdsx5m$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

FD = "${libdir}/enigma2/python/Plugins/SystemPlugins/X5MFrontDisplay"

do_install() {
    install -d ${D}${sysconfdir}/init.d ${D}${sysconfdir}/rcS.d
    install -m 0755 ${S}/x5m-frontpanel ${D}${sysconfdir}/init.d/x5m-frontpanel
    ln -s ../init.d/x5m-frontpanel ${D}${sysconfdir}/rcS.d/S50x5m-frontpanel

    install -d ${D}${libdir}/x5m
    install -m 0755 ${S}/frontpanel.py ${D}${libdir}/x5m/frontpanel.py

    install -d ${D}${FD}
    install -m 0644 ${S}/X5MFrontDisplay/__init__.py ${D}${FD}/__init__.py
    install -m 0644 ${S}/X5MFrontDisplay/plugin.py ${D}${FD}/plugin.py
    install -m 0644 ${S}/X5MFrontDisplay/plugin.png ${D}${FD}/plugin.png
    install -m 0644 ${S}/X5MFrontDisplay/plugin-fhd.png ${D}${FD}/plugin-fhd.png
}

FILES:${PN} = "${sysconfdir}/init.d/x5m-frontpanel ${sysconfdir}/rcS.d/S50x5m-frontpanel ${libdir}/x5m/frontpanel.py ${FD}"
RDEPENDS:${PN} = "amlx5m-boot-system x5m-open-kmods python3-core"
