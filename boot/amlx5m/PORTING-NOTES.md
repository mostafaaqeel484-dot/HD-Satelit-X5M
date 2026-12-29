# amlx5m boot system — HD Satelit port

This port keeps the original `amlx5m/` boot system from
`3bdlios/x5m-images` separate from the HD Satelit GPL-2.0-only sources and recipes.
The imported boot-system source remains GPL-3.0-only.

## Original X5M boot components

- `init`: initramfs init, eMMC read-only protection, USB/SD discovery and slot switch_root
- `lib/amlx5m/`: graphical DRM boot menu and recovery, Arabic/English UI, storage and slots,
  remote learning, Android handling and boot-image validation
- `boot/aml_autoscript.txt` and `tools/mkscript.py`: vendor U-Boot script generation
- `tools/mkbootimg.py`: Android boot-image v0 builder for kernel and recovery
- `tools/build-initramfs.sh`: amlx5m initramfs builder
- `slot/`: slot confirmation, clean shutdown and checked boot-system updater
- `enigma2/X5MBoot/`: Enigma2 control plugin for startup settings, update and recovery

## HD Satelit integration now present

- `meta-local/conf/machine/hdsx5m.conf`: dedicated S905X5M/S7D machine based on the
  OE-Alliance 6.0 SC2/Amlogic SD base, with the X5M kernel/media revisions pinned.
- `meta-local/classes/x5m-images.bbclass`: the original X5M tar-rootfs image class,
  including the X5M name check and PAM fix.
- `meta-local/recipes-local/amlx5m/amlx5m-boot-system.bb`: packages the original Enigma2
  X5M Boot plugin, support modules, checked updater, startup/recovery services and artwork.
- The original learned-remote flow is packaged too: `x5m-ir-keymap`, its udev rule and
  `ir-wakeup.py`; the deep-standby wake helper still requires the matching X5M wake module.
- `image/x5m-usb-image.py`: creates a regular USB/SD disk-image file with the original
  FAT boot partition, raw 64 MiB kernel partition, ext4 slot-data partition and STARTUP
  records. It does not open physical block devices.
- `image/hdsx5m-build-image.json` and `image/README-X5M-USB.md`: pinned boot-kernel
  download, per-board DTB input and image build instructions.
- `boot/amlx5m-platform/`: original X5M Enigma2 control scripts and boot-menu artwork.
  The X5M Boot plugin has one local typo correction in its save-state callback
  (`told` to `old`) so saving settings does not raise a NameError.

## Provenance and licensing

- Upstream repository: https://github.com/3bdlios/x5m-images
- Exact imported revision: see `UPSTREAM-REVISION.txt`
- Boot-system source: GPL-3.0-only (see `COPYING` and upstream notices).
- Original copyright headers and source notices are retained.
- This GPL-3.0 boot integration remains isolated from HD Satelit's GPL-2.0-only sources.

## Safety and outstanding validation

The vendor U-Boot autostart operation remains opt-in. The build, package installation and
first boot do not alter U-Boot environment variables. The user-visible opt-in path retains
the original environment backup/restore checks.

The boot initramfs marks the internal eMMC read-only before presenting the menu. Android
user partitions are not mounted read-write. This branch contains no eMMC installation or
flashing path; the image assembler only creates regular files.

The GitHub Actions packager checks have passed, including an end-to-end synthetic USB disk
image build with a temporary rootfs, kernel and DTB. This validates the packaging script only;
it is not a BitBake build and does not verify the receiver boot chain.

The image has **not** yet been built or tested on the physical receiver. The exact-board
`dtb.img` must be supplied from the working X5M device/media; do not substitute an X3, X4,
or another board DTB. Remaining validation includes BitBake parsing/build, USB U-Boot
discovery, partition growth, Enigma2 start confirmation, Android fallback, the three-failure
recovery path, boot-image update rollback, DVB/GX1137 operation and Android preservation.
Do not publish an installable image until those checks pass.
