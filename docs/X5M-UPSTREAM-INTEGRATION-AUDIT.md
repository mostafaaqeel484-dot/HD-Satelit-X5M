# X5M upstream integration audit

Date: 2026-12-29

## Source of truth inspected

- Upstream: https://github.com/3bdlios/x5m-images
- Upstream `main` commit inspected: `8d560b74e80256049cac4884e63e6a1eee89a204`
- HD Satelit port: `work/x5m-usb-port`
- Target: Amlogic S905X5M / S7D, Linux 5.15.196, GX1137, removable USB/SD boot.

## What the upstream repository actually provides

The upstream repository contains more than the boot-menu source:

- `amlx5m/`: the boot/initramfs, slot handling, recovery/update helpers, Android handling and Enigma2 X5M Boot plugin.
- `drivers/`: public X5M driver sources and the GX1137 bridge source. The vendor object `gx1137-core.o_shipped` is not published.
- `meta-x5m/`: an OpenEmbedded layer for the upstream OpenATV 8.0.1 X5M image.
- `feed-8.0.1/`: prebuilt X5M IPK packages, including the pinned 5.15.196 GX1137 module.
- `json/amlx5m.json`: amlx5m release metadata.

The upstream machine is `x5m`, uses `gtmedia-sc2.inc`, load address `0x10000000`, hides `mmcblk0`, and uses the X5M-specific `x5m-images` image class. Its kernel, media and selected Enigma2 revisions are pinned in `meta-x5m/conf/machine/x5m.conf`.

## Why the HD Satelit port does not copy the entire upstream meta layer

The upstream `meta-x5m/README.md` explicitly says that its layer is not a complete standalone build input. It lists unpublished/missing inputs:

- `drivers/gx1137/gx1137-core.o_shipped`
- six S905X5M video/TEE/supplicant/loader files
- `libx5m-record-route.so`
- the Enigma2 box-name patch `0021-x5m-box-name.patch`
- OE-Alliance branding and remote-control bbappends
- the upstream image assembler `mkimage-src.py`

It also documents an OpenATV/OE-Alliance build, not an HD Satelit distro build. Copying the whole layer into HD Satelit would introduce duplicate machine, image and package definitions and would not solve the missing vendor inputs.

The current HD Satelit branch therefore keeps its own `hdsx5m` machine and HD Satelit image, while importing the original amlx5m boot system and integrating X5M hardware support through separate local recipes. This separation is intentional.

## Existing port integration reviewed

The current branch already contains:

- `boot/amlx5m/`: imported upstream boot system.
- `boot/amlx5m-platform/`: HD Satelit platform integration and X5M UI assets.
- `meta-local/conf/machine/hdsx5m.conf`: dedicated HD Satelit machine, with `hdsx5m:x5m` overrides and the pinned upstream kernel/media revisions.
- `meta-local/dynamic-layers/amlogic-layer/gtmedia/linux-gtx_5.15.196.bbappend`: X5M kernel patch and machine-specific compatibility wiring.
- Separate recipes for the boot system, audio compatibility, public kernel modules, the pinned GX1137 prebuilt, front panel, CA and open helper libraries.
- `image/x5m-usb-image.py`: regular-file USB/SD image assembler; it does not write to a physical block device.
- `tools/x5m-capture-board.sh`: read-only capture of the exact receiver DTB and board/module information.

The separate GX1137 package verifies the pinned module's SHA-256, 5.15.196 vermagic and imported symbol CRCs against the kernel `Module.symvers`. The tuner start command remains manual pending validation of the exact board DTB and frontend.

## Pinned boot kernel

Upstream `json/amlx5m.json` identifies amlx5m `0.9.8` and publishes:

- URL: https://github.com/3bdlios/x5m-images/releases/download/amlx5m-0.9.8/kernel.img
- SHA-256: `a3c7fb52558804baf76d59f388b50602ef42a636fe0376e98b568283fef2bbf9`
- Size: 31,213,568 bytes

The HD Satelit image configuration already pins this checksum. The tag's release kernel is used as the boot-system kernel; it must not be confused with the OE kernel source revision used to build kernel modules.

## Next required engineering steps

1. Obtain `/tmp/x5m-board-capture.tar.gz` from the actual receiver and validate the captured DTB against its model/compatible strings. Do not substitute an X3/X4 or another board DTB.
2. Provision the documented OE-Alliance 6.0 build environment and HD Satelit local source trees; the current GitHub Actions workflow only tests syntax/configuration and a synthetic disk image.
3. Run BitBake for `MACHINE=hdsx5m`, resolve any real recipe/provider/patch failures, and confirm the resulting rootfs tarball contains all required packages.
4. Check the pinned OE kernel patch applies cleanly to the exact kernel source and that the external X5M modules build against that kernel.
5. Assemble the USB image with the exact board DTB, inspect partition layout and boot files, then test on the physical receiver: USB discovery, slot start confirmation, Enigma2 startup, Android fallback, recovery and rollback.
6. Only after those tests, publish a ZIP image. Do not enable U-Boot autostart by default and do not write to eMMC.

## Current status

The repository has useful source integration and synthetic packaging checks, but there is no verified full BitBake build or physical-receiver boot result yet. The next blocking input for board-specific packaging is the read-only receiver capture archive containing the exact DTB. Proprietary video/TEE and record-route components also remain unavailable in the public upstream source and must be obtained from an authorized matching build or deliberately left unsupported; unrelated binaries must not be substituted.
