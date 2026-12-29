# HD Satelit X5M port — engineering status

## Target

- SoC: Amlogic S905X5M (S7D)
- Linux kernel ABI: 5.15.196 (must match the tested X5M vendor modules)
- Tuner/demodulator: GX1137 using the X5M driver set
- Boot and root filesystem: removable USB storage
- Internal Android/eMMC: preserve; this port must not write to eMMC

## Development branch

All work remains isolated from `main` on branch `work/x5m-usb-port`.

## Source inputs

- HD Satelit image and OpenEmbedded layer: this repository, upstream project by Monea Software.
- X5M platform layer, boot files and driver references: https://github.com/3bdlios/x5m-images
- OE-Alliance build environment: branch `6.0` / `blacksail`, following the HD Satelit build documentation.

## Completed

- [x] Verified repository access and isolated development branch.
- [x] Recorded the target requirements and non-destructive USB-only constraint.
- [x] Audited the public X5M machine configuration, layer dependencies, recipes, tuner startup and module requirements.
- [x] Audited HD Satelit's HK1 removable-media machine, HDSatelit rootfs recipe and existing USB transport class.
- [x] Documented the incompatibilities and integration design in [X5M-INTEGRATION-AUDIT.md](X5M-INTEGRATION-AUDIT.md).

## Confirmed engineering constraints

1. The HD Satelit HK1 configuration is S905X3/SM1 only. It is a reference for removable-media/eMMC protection, not a valid X5M machine or tuner configuration.
2. The HDSatelit USB transport class has a fixed allow-list and archive layouts for existing receivers. X5M needs its own image assembler/transport; it must not be added to the allow-list before that implementation exists.
3. The X5M OpenEmbedded layer targets OpenATV. Its package feed and distro settings cannot be copied into the HDSatelit distro unchanged.
4. The X5M public source still documents missing build inputs: Enigma2 box-name patch, OE-Alliance branding/remote appends, image assembler, GX1137 vendor core object and vendor firmware/TEE/runtime files.
5. X5M modules must match the exact 5.15.196 kernel build, including vermagic, architecture and symbol versions.
6. Recipes have different licence declarations (GPL-2.0-only, GPL-3.0-only and CLOSED). Vendor files must retain provenance and redistribution restrictions.

## Next implementation steps

- [ ] Verify the exact OE-Alliance Amlogic/GTX common machine includes used by the HDSatelit build before authoring the X5M machine definition.
- [ ] Define a distinct HDSatelit X5M machine integration without colliding with the external X5M layer's `x5m.conf`.
- [ ] Add and validate X5M 5.15.196 kernel-module packaging, including a machine ABI report.
- [ ] Implement X5M-specific USB image assembly with explicit removable-media output and rejection of eMMC targets.
- [ ] Resolve all missing source/vendor inputs through authorized sources; fail the build when a required file is absent.
- [ ] Build in the pinned environment, then test boot, tuner/demux/CA, audio/video, remote, networking, reboot and shutdown on hardware.

## Safety and release gate

Do not publish or install a flashable image until the build is reproducible and the physical S905X5M receiver has passed the full test list. No eMMC flashing, partition editing, internal multiboot installation or recovery writes are in scope. A source audit or BitBake parse is not proof of a bootable image.

## Current status

The integration audit is committed. No X5M machine configuration, bootable image or hardware test has been completed yet.
