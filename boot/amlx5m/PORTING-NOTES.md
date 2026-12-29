# amlx5m boot system — HD Satelit port

This directory contains the complete upstream `amlx5m/` boot-system source tree from
`3bdlios/x5m-images`, imported byte-for-byte. It is kept separate from the HD Satelit
GPL-2.0-only layer and recipes.

## Included original components

- `init`: dedicated initramfs init, eMMC protection, USB/SD discovery and slot switch_root
- `lib/amlx5m/`: graphical boot menu and recovery, DRM display, Arabic/English UI,
  storage and slot management, remote learning, Android handling and image validation
- `boot/aml_autoscript.txt` and `tools/mkscript.py`: vendor U-Boot startup scripts
- `tools/mkbootimg.py`: kernel/recovery Android boot-image v0 builder
- `tools/build-initramfs.sh`: initramfs builder
- `slot/`: slot confirmation, clean shutdown and checked boot-system updater
- `enigma2/X5MBoot/`: Enigma2 control plugin for menu settings, update and recovery
- `share/`: boot-menu fonts and logos, including HD Satelit

## Provenance and license

- Upstream: https://github.com/3bdlios/x5m-images
- Exact upstream revision: see `UPSTREAM-REVISION.txt`
- License: GPL-3.0-only; see `COPYING` and upstream notices.
- Original copyrights and file contents are preserved.

## Integration status

The original boot-system source is present in this repository, but is not yet integrated
into the HD Satelit image build. Next steps are to add the X5M boot packages and initramfs
assembly, reproduce the boot/data partition layout and STARTUP records, and connect the
existing HDS image recipe to the X5M image packager without changing the original menu,
recovery, slot or update behavior.

The U-Boot environment autostart operation must remain opt-in. No environment write is
part of build, installation or first boot. If a user explicitly enables power-on USB
autostart, preserve the upstream backup/restore procedure and first validate the exact
U-Boot environment on the target model. Android user partitions must never be mounted
read-write or altered.

No eMMC flashing route is in scope. Do not publish an installable image until USB-only
boot, Android fallback, three-failure recovery, update fallback and Android preservation
have passed hardware tests.
