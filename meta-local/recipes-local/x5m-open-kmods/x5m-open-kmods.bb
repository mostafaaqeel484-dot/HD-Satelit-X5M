# SPDX-License-Identifier: GPL-2.0-only
# The public X5M display, SC2 key-table and IR-wakeup modules. The GX1137 vendor
# core is intentionally excluded because its required shipped object is not public.
SUMMARY = "Open S905X5M display, SC2 key-table and IR wake-up kernel modules"
DESCRIPTION = "Builds the three independent X5M kernel modules against the exact OE-A kernel build: x5m_display, x5m_seckey and x5m_ir_wakeup. It does not build the private GX1137 vendor bridge."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://seckey/main.c;beginline=1;endline=4;md5=7a88f7ec6d8b1ba1a8f3efb5c5f2b9d8"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "file://drivers/"
S = "${UNPACKDIR}/drivers"

COMPATIBLE_MACHINE = "^hdsx5m$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit module

EXTRA_OEMAKE += "KERNEL_SRC=${STAGING_KERNEL_DIR}"

# Each subdirectory is a standalone external module. The wrapper Makefile
# builds them separately so the missing gx1137-core.o_shipped is never requested.
MAKE_TARGETS = "modules"

do_compile() {
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    oe_runmake KERNEL_PATH=${STAGING_KERNEL_DIR} \
        KERNEL_VERSION=${KERNEL_VERSION} \
        ${KERNEL_TOOLCHAIN_ARGS} \
        O=${STAGING_KERNEL_BUILDDIR} \
        KBUILD_EXTRA_SYMBOLS="${KBUILD_EXTRA_SYMBOLS}" \
        modules
}

do_install() {
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    oe_runmake KERNEL_PATH=${STAGING_KERNEL_DIR} \
        KERNEL_VERSION=${KERNEL_VERSION} \
        ${KERNEL_TOOLCHAIN_ARGS} \
        O=${STAGING_KERNEL_BUILDDIR} \
        KBUILD_EXTRA_SYMBOLS="${KBUILD_EXTRA_SYMBOLS}" \
        MODLIB="${D}${KERNEL_MODULE_INSTALL_PREFIX}" \
        INSTALL_FW_PATH="${D}${firmwaredir}" \
        modules_install
}

FILES:${PN} += "${nonarch_base_libdir}/modules/${KERNEL_VERSION}/"
INSANE_SKIP:${PN} += "already-stripped"
