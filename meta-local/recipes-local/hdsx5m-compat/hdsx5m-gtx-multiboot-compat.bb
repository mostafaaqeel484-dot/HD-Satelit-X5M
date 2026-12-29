SUMMARY = "Empty compatibility provider for GT Combo multiboot on HD Satelit X5M"
DESCRIPTION = "The shared OE-Alliance SD image metadata can request gtx-multiboot and resizerootfs. The X5M USB target has its own amlx5m boot system and expands its data partition and filesystem itself. These empty providers satisfy the inherited metadata without installing GT Combo boot scripts or a duplicate root filesystem resizer."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

PV = "1.0"
PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "^hdsx5m$"

PROVIDES += "gtx-multiboot resizerootfs"
ALLOW_EMPTY:${PN} = "1"
RPROVIDES:${PN} += "gtx-multiboot resizerootfs"
