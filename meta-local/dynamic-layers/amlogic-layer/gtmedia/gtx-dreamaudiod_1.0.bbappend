# SPDX-License-Identifier: GPL-2.0-only
# X5M audio route. Copyright 2026 FARES3NZI.
PR:x5m = "r6"

do_x5m_audio_route() {
    :
}

do_x5m_audio_route:x5m() {
    set -eu
    f=${S}/dreamaudiod.cpp
    test -s "$f"
    sed -i \
        -e 's#: "hw:0,2";#: "hw:0,1";#' \
        -e 's#"HDMITX Audio Source Select", hbr ? 1 : 0)#"HDMITX Audio Source Select", hbr ? 1 : 3)#' \
        -e 's#"HDMITX Audio Source Select", 0);#"HDMITX Audio Source Select", 3);#' \
        -e 's#if (m_ctl \&\& p != 2) {#if (m_ctl \&\& hbr) {#' \
        "$f"
}

do_x5m_audio_route[dirs] = "${S}"
addtask x5m_audio_route after do_unpack before do_configure
