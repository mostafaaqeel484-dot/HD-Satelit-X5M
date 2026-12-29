# SPDX-License-Identifier: GPL-3.0-only
# HD Satelit X5M rootfs output class, matching the original amlx5m image class.
# The raw USB disk is assembled separately by the X5M USB image packer.
IMAGE_FSTYPES += "tar.bz2"

X5M_FOREIGN_NAMES = "amlx[0-9]sd"
ROOTFS_POSTPROCESS_COMMAND:append = " x5m_check_names"
x5m_check_names () {
    hits=${WORKDIR}/x5m-foreign-names.txt
    ( cd ${IMAGE_ROOTFS} && { find . | grep -iE '${X5M_FOREIGN_NAMES}' || true; grep -rlaiE '${X5M_FOREIGN_NAMES}' . 2>/dev/null || true; } ) | sort -u > $hits
    if [ -s $hits ]; then
        bbwarn "X5M: $(wc -l < $hits) files still carry another boot system's name (${X5M_FOREIGN_NAMES}), see $hits"
    fi
}
