# SPDX-License-Identifier: CLOSED
# HD Satelit X5M media firmware integration. Vendor binaries and TEE assets are supplied
# in the checked x5m-audio.tgz and x5m-video.tgz source archives.
SUMMARY = "HD Satelit X5M audio daemon and S905X5M TEE video firmware"
DESCRIPTION = "Installs the X5M-tested dreamaudiod binary and TEE video firmware loader."
LICENSE = "CLOSED"
PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "(^|:)hdsx5m(:|$)"

FILESEXTRAPATHS:prepend := "${THISDIR}/../../../..:"
SRC_URI = "file://x5m-audio.tgz;unpack=0 file://x5m-video.tgz;unpack=0"
S = "${WORKDIR}"
INHIBIT_PACKAGE_STRIP = "1"

do_install() {
    set -eu
    audio="${WORKDIR}/x5m-audio.tgz"
    video="${WORKDIR}/x5m-video.tgz"
    test -s "$audio" || bbfatal "missing X5M audio archive"
    test -s "$video" || bbfatal "missing X5M video archive"

    # Reject absolute and parent-traversal paths before unpacking either archive.
    for archive in "$audio" "$video"; do
        while IFS= read -r member; do
            case "$member" in
                /*|../*|*/../*|*/..) bbfatal "unsafe path in X5M archive: $member" ;;
            esac
        done <<EOF_MEMBERS
$(tar -tzf "$archive")
EOF_MEMBERS
    done

    install -d ${D}
    tar --no-same-owner -xzf "$audio" -C ${D}
    tar --no-same-owner -xzf "$video" -C ${D}

    # TEE firmware preload must run during rcS before Enigma2/video playback starts.
    install -d ${D}${sysconfdir}/rcS.d
    ln -snf ../init.d/x5m-video ${D}${sysconfdir}/rcS.d/S20x5m-video
}

FILES:${PN} = "/usr/bin/dreamaudiod /usr/lib/x5m /etc/init.d/x5m-video /etc/rcS.d/S20x5m-video"
RDEPENDS:${PN} = "python3-core coreutils psmisc"
