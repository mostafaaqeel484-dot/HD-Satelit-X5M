# SPDX-License-Identifier: GPL-3.0-only
# HD Satelit integration of the original amlx5m X5M boot controls.
SUMMARY = "amlx5m X5M boot menu, recovery and Enigma2 controls"
DESCRIPTION = "Original S905X5M amlx5m Enigma2 control plugin, checked updater, slot confirmation and shutdown support. U-Boot autostart remains opt-in."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${UNPACKDIR}/amlx5m/COPYING;md5=1ebbd3e34237af26da5dc08a4e440464"

FILESEXTRAPATHS:prepend := "${THISDIR}/../../../boot:"
SRC_URI = "file://amlx5m/ file://amlx5m-platform/"

PV = "${@open(d.expand('${THISDIR}/../../../boot/amlx5m/VERSION')).read().strip()}"
S = "${UNPACKDIR}"

PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "^hdsx5m$"

inherit update-rc.d

INITSCRIPT_PACKAGES = "${PN}"
INITSCRIPT_NAME:${PN} = "amlx5m-ok"
INITSCRIPT_PARAMS:${PN} = "start 99 3 ."

E2_PLUGIN = "${libdir}/enigma2/python/Plugins/SystemPlugins/X5MBoot"
E2_COMPONENTS = "${libdir}/enigma2/python/Components"
X5M_DATA = "${datadir}/enigma2/x5m"

do_install() {
    # Enigma2 control plugin and its shared UI component.
    install -d ${D}${E2_PLUGIN} ${D}${E2_COMPONENTS}
    for f in __init__.py plugin.py plugin.png plugin-fhd.png; do
        install -m 0644 ${S}/amlx5m/enigma2/X5MBoot/$f ${D}${E2_PLUGIN}/$f
    done
    install -m 0644 ${S}/amlx5m-platform/X5MLook.py ${D}${E2_COMPONENTS}/X5MLook.py

    # Boot-system update command and opt-in U-Boot environment selector.
    install -d ${D}${bindir} ${D}${sbindir}
    install -m 0755 ${S}/amlx5m/slot/amlx5m-update ${D}${bindir}/amlx5m-update
    install -m 0755 ${S}/amlx5m-platform/x5m-autostart ${D}${sbindir}/x5m-autostart
    install -m 0755 ${S}/amlx5m-platform/x5m-ir-keymap ${D}${sbindir}/x5m-ir-keymap
    install -d ${D}${libdir}/x5m ${D}${sysconfdir}/udev/rules.d
    install -m 0755 ${S}/amlx5m-platform/ir-wakeup.py ${D}${libdir}/x5m/ir-wakeup.py
    install -m 0644 ${S}/amlx5m-platform/81-x5m-remote.rules ${D}${sysconfdir}/udev/rules.d/81-x5m-remote.rules
    install -m 0644 ${S}/amlx5m-platform/82-x5m-wifi.rules ${D}${sysconfdir}/udev/rules.d/82-x5m-wifi.rules

    # Python modules used by the plugin and recovery/update helpers.
    install -d ${D}${libdir}/amlx5m/amlx5m ${D}${datadir}/amlx5m
    install -m 0644 ${S}/amlx5m/VERSION ${D}${datadir}/amlx5m/VERSION
    for f in ${S}/amlx5m/lib/amlx5m/*.py; do
        install -m 0644 "$f" ${D}${libdir}/amlx5m/amlx5m/
    done

    # Slot-good confirmation and clean shutdown/reboot handlers.
    install -d ${D}${sysconfdir}/init.d ${D}${sysconfdir}/rcS.d \
        ${D}${sysconfdir}/rc3.d ${D}${sysconfdir}/rc6.d
    install -m 0755 ${S}/amlx5m/slot/amlx5m-ok ${D}${sysconfdir}/init.d/amlx5m-ok
    install -m 0755 ${S}/amlx5m/slot/amlx5m-sync ${D}${sysconfdir}/init.d/amlx5m-sync
    install -m 0755 ${S}/amlx5m-platform/x5m-multiboot ${D}${sysconfdir}/init.d/x5m-multiboot
    install -m 0755 ${S}/amlx5m-platform/x5m-hdd ${D}${sysconfdir}/init.d/x5m-hdd
    install -m 0755 ${S}/amlx5m-platform/x5m-cpufreq ${D}${sysconfdir}/init.d/x5m-cpufreq
    install -m 0755 ${S}/amlx5m-platform/x5m-reboot ${D}${sysconfdir}/init.d/x5m-reboot
    ln -s x5m-reboot ${D}${sysconfdir}/init.d/x5m-reboot-prepare
    ln -s ../init.d/x5m-hdd ${D}${sysconfdir}/rcS.d/S30x5m-hdd
    ln -s ../init.d/x5m-multiboot ${D}${sysconfdir}/rcS.d/S41x5m-multiboot
    ln -s ../init.d/x5m-cpufreq ${D}${sysconfdir}/rc3.d/S99x5m-cpufreq
    ln -s ../init.d/x5m-reboot-prepare ${D}${sysconfdir}/rc6.d/S35x5m-reboot-prepare
    install -m 0755 ${S}/amlx5m-platform/x5m-wifi ${D}${sysconfdir}/init.d/x5m-wifi
    ln -s ../init.d/x5m-wifi ${D}${sysconfdir}/rcS.d/S25x5m-wifi
    ln -s ../init.d/x5m-reboot ${D}${sysconfdir}/rc6.d/S89x5m-reboot

    # Exact upstream X5M plugin artwork for both 720p and 1080p Enigma2 desktops.
    for size in 720 1080; do
        install -d ${D}${X5M_DATA}/$size
        for f in ${S}/amlx5m-platform/images/$size/*.png; do
            install -m 0644 "$f" ${D}${X5M_DATA}/$size/
        done
    done

    # Keep the complete source notices with the installed GPL-3.0 component.
    install -d ${D}${docdir}/amlx5m
    install -m 0644 ${S}/amlx5m/COPYING ${S}/amlx5m/README.md \
        ${S}/amlx5m/UPSTREAM-REVISION.txt ${D}${docdir}/amlx5m/
    install -m 0644 ${S}/amlx5m/PORTING-NOTES.md ${D}${docdir}/amlx5m/

    # S905X5M TEE video firmware preload service. Vendor TEE payload is installed
    # separately by the device owner; only the loader and init service are public.
    install -m 0755 ${S}/amlx5m/slot/x5m-video-init.py ${D}${libdir}/x5m/video-init.py
    install -m 0755 ${S}/amlx5m-platform/x5m-video ${D}${sysconfdir}/init.d/x5m-video
    ln -s ../init.d/x5m-video ${D}${sysconfdir}/rcS.d/S05x5m-video
}

pkg_postinst:${PN}:append() {
    if [ -n "$D" ]; then OPT="-r $D"; else OPT=""; fi
    update-rc.d $OPT amlx5m-sync start 88 0 6 . >/dev/null
}

pkg_postrm:${PN}:append() {
    update-rc.d -f amlx5m-sync remove >/dev/null || true
}

FILES:${PN} = "${E2_PLUGIN} ${E2_COMPONENTS}/X5MLook.py ${bindir}/amlx5m-update \
    ${sbindir}/x5m-autostart ${sbindir}/x5m-ir-keymap ${libdir}/x5m ${libdir}/amlx5m ${sysconfdir}/udev/rules.d ${sysconfdir}/init.d \
    ${sysconfdir}/rcS.d/S30x5m-hdd ${sysconfdir}/rcS.d/S25x5m-wifi ${sysconfdir}/rcS.d/S41x5m-multiboot ${sysconfdir}/rc3.d/S99x5m-cpufreq ${sysconfdir}/rc6.d \
    ${X5M_DATA} ${datadir}/amlx5m/VERSION ${docdir}/amlx5m"
FILES:${PN} += "${sysconfdir}/rcS.d/S05x5m-video"

RDEPENDS:${PN} = "python3-core python3-ctypes python3-fcntl python3-netclient util-linux-blkid util-linux-sfdisk e2fsprogs-mke2fs ir-keytable"
