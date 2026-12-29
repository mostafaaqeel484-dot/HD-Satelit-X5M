# HD Satelit X5M port — engineering status

## Target

- SoC: Amlogic S905X5M (S7D)
- Linux kernel ABI: 5.15.196 (must match the tested X5M vendor modules)
- Tuner/demodulator: GX1137 using the X5M driver set
- Boot and root filesystem: removable USB storage
- Internal Android/eMMC: preserve; this port must not write to eMMC

## Development branch

This work is isolated from `main` on branch `work/x5m-usb-port`.

## Source inputs

- HD Satelit image and OpenEmbedded layer: this repository, upstream project by Monea Software.
- X5M platform layer, boot files and driver references: https://github.com/3bdlios/x5m-images
- OE-Alliance build environment: branch `6.0`, following the HD Satelit build documentation.

## Porting rules

1. Do not reuse the S905X3/SM1 device tree, boot image, tuner configuration or vendor binaries as if they were S905X5M-compatible.
2. Keep the X5M kernel at 5.15.196 and validate every out-of-tree module against `uname -r`, vermagic and the target kernel configuration.
3. Integrate the GX1137 driver and its dependencies as a platform-specific recipe/package. Preserve vendor-owned binary objects unchanged and document their provenance and redistribution status.
4. Keep USB boot separate from eMMC installation/update classes. No eMMC partition writes, multiboot installation or internal recovery hooks are part of this target.
5. Do not publish a flashable image until the boot chain, DTB, rootfs UUID/PARTUUID handling, DVB frontend, demux, audio/video, remote control and reboot/poweroff have been tested on the physical S905X5M box.

## Known blockers to resolve before a reproducible image build

The published X5M layer currently documents missing build inputs, including the Enigma2 box-name patch, OE-Alliance branding/remote bbappends, the image assembler, GX1137 vendor core object and several vendor firmware/TEE/runtime files. These must be recovered from authorized sources or replaced with reproducible, legally distributable implementations. A successful compile must not be claimed until these are resolved.

## Work sequence

- [ ] Audit the exact HD Satelit base revision and the target X5M layer revisions.
- [ ] Compare HD Satelit's S905X3 removable-media machine with the X5M boot implementation; reuse only generic USB-rootfs concepts, not SM1 hardware settings.
- [ ] Define the X5M machine configuration and required OE-Alliance overrides.
- [ ] Package kernel 5.15.196, GX1137 and the other X5M modules with ABI checks.
- [ ] Implement a USB-only image assembly path and verify it cannot target eMMC.
- [ ] Build in a pinned Ubuntu 24.04/OE-Alliance 6.0 environment.
- [ ] Test on hardware and publish checksums, logs and recovery instructions.

## Current status

Repository access and write permissions were verified. The development branch has been created. This file records the initial target and safety constraints; it is not a claim that an image has been built or tested.
