# SPDX-License-Identifier: GPL-3.0-only
# Public X5M helper integrations; proprietary record-route and TEE firmware are intentionally excluded.
SUMMARY = "Open X5M audio routing, screenshot capture and timeshift compatibility helpers"
DESCRIPTION = "Builds the source-available X5M audio-route and GE2D screenshot interposers and installs the optional EIT timeshift compatibility plugin. It does not include the unpublished record-route library or video TEE firmware."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "file://src/audio-route.c file://src/grab.c file://src/copyright.c \
    file://X5MTimeshiftCompat/ file://NOTICE file://NOTICE-FARES3NZI.txt \
    file://BINARY-ATTRIBUTION-FARES3NZI.json file://grab-chipset"
S = "${UNPACKDIR}"

COMPATIBLE_MACHINE = "^hdsx5m$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_compile() {
    ${CC} ${CFLAGS} ${LDFLAGS} -shared -fPIC \
        -o libx5m-audio-route.so ${S}/src/audio-route.c ${S}/src/copyright.c
    ${CC} ${CFLAGS} ${LDFLAGS} -shared -fPIC \
        -o libx5m-grab.so ${S}/src/grab.c ${S}/src/copyright.c
}

do_install() {
    install -d ${D}${libdir}/x5m ${D}${libdir}/enigma2/python/Plugins/SystemPlugins/X5MTimeshiftCompat \
        ${D}${docdir}/x5m
    install -m 0755 libx5m-audio-route.so libx5m-grab.so ${D}${libdir}/x5m/
    install -m 0644 ${S}/grab-chipset ${D}${libdir}/x5m/grab-chipset
    install -m 0644 ${S}/X5MTimeshiftCompat/__init__.py ${D}${libdir}/enigma2/python/Plugins/SystemPlugins/X5MTimeshiftCompat/
    install -m 0644 ${S}/X5MTimeshiftCompat/plugin.py ${D}${libdir}/enigma2/python/Plugins/SystemPlugins/X5MTimeshiftCompat/
    install -m 0644 ${S}/NOTICE ${S}/NOTICE-FARES3NZI.txt ${S}/BINARY-ATTRIBUTION-FARES3NZI.json ${D}${docdir}/x5m/
}

FILES:${PN} = "${libdir}/x5m ${libdir}/enigma2/python/Plugins/SystemPlugins/X5MTimeshiftCompat ${docdir}/x5m"
RDEPENDS:${PN} = "python3-core"
INSANE_SKIP:${PN} += "ldflags"
