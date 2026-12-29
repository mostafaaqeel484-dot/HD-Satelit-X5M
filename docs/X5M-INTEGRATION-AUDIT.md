# X5M integration audit for HD Satelit

Date: 2026-12-29

## Decision

Do not copy the X5M OpenATV machine configuration into HD Satelit unchanged, and do not extend the existing S905X3 HK1 machine by changing its name. The target needs a separate X5M machine integration and a separate USB image-assembly path.

The HD Satelit S905X3 configuration is useful only as a reference for preserving internal storage: it removes the GT Combo eMMC/multiboot image classes and sets `MTD_BLACK = "mmcblk0"`. It explicitly identifies its hardware as S905X3/SM1 and uses the S905X3 HK1 DTB, so none of those hardware or tuner settings are valid for S905X5M.

## Findings confirmed from source

### HD Satelit side

- `meta-local/conf/layer.conf` supports the OE-Alliance 6.0-era `blacksail` layer series and activates its Amlogic-specific dynamic appends only when the `amlogic-layer` collection is present.
- `meta-local/conf/machine/hk1box.conf` derives from the OE-Alliance GT Combo machine configuration, removes GT Combo eMMC/multiboot packages, disables the GT Media image class, and blacklists `mmcblk0`. This is a useful removable-media safety pattern, not an X5M hardware template.
- `meta-local/recipes-local/images/hdsatelit-image.bb` is the HDSatelit rootfs image recipe.
- `meta-local/classes/hds-usb-image.bbclass` implements USB transport for a fixed list of existing machines. X5M is not in that list, and its archive layouts are tailored to those receivers. Reusing it without an X5M-specific transport implementation would be unsafe and incomplete.
- HDSatelit's distro defaults to `HDS_VARIANTA = "nand"`; selecting the generic USB variant is explicitly guarded by a machine allow-list. X5M must not be added to that list until its boot and archive format are implemented and tested.

### X5M side

- The public X5M layer targets S905X5M/S7D and pins the 5.15.196 kernel and several media/Enigma2 revisions. Its machine definition uses `amlsd.inc` plus the SC2-specific include, removes the `amlx3sd-*` packages, adds X5M packages, leaves `KERNEL_DEVICETREE` empty because the receiver supplies its own `dtb.img`, and sets `MTD_BLACK = "mmcblk0"`.
- The X5M layer declares dependencies on `core`, `oe-alliance-layer`, and `amlogic-layer`; its declared OE layer series is `blacksail`, which aligns with the compatibility series declared by HD Satelit's local layer.
- `x5m-images.bbclass` only adds a `tar.bz2` rootfs and checks foreign machine names. The full bootable USB image is assembled separately. The X5M layer README explicitly lists the assembler `mkimage-src.py` as a missing build input.
- The X5M README also lists the Enigma2 box-name patch and OE-Alliance branding/remote appends as missing. These need HDSatelit-specific equivalents or an explicit, reviewed integration; they must not be assumed to exist.
- The X5M driver recipe depends on `x5m-kmods` and on the GX1137/NIM/display/IR modules. The driver README states that `gx1137-core.o_shipped` is a vendor object from `aml_media.ko` and is not present in the public repository. The X5M tuner startup script also requires a matching companion DTB and validates the detected frontend name before enabling the NIM layer.
- The X5M package builder is tied to an OpenATV staging tree and a specific external kernel-module staging directory. It is not a drop-in HD Satelit BitBake build step.
- The X5M recipes have different declared licences: for example, `x5m-ca` and `x5m-drivers` are GPL-2.0-only; `x5m-base` and `amlx5m-boot` are GPL-3.0-only; the vendor video/TEE firmware recipe is `CLOSED`. Vendor objects and firmware must retain their provenance and redistribution restrictions.

## Integration design

1. Keep the HD Satelit distro and Enigma2 stack. Do not switch the HDSatelit build to the OpenATV distro or use the X5M OpenATV feed as the HDSatelit feed.
2. Add a distinct X5M machine integration under the HD Satelit layer, avoiding a same-name collision with the external X5M machine file. It may reuse only the verified OE-Alliance Amlogic/GTX common BSP pieces; all S7D-specific settings, driver dependencies, machine identity and DTB handling must be explicit.
3. Bring in X5M kernel modules as a machine-architecture package set only after each module is checked against the exact 5.15.196 kernel build: vermagic, architecture, symbol versions, dependencies and `depmod` output. Do not substitute S905X3 modules.
4. Implement an X5M-only image transport/assembler. It must consume the HDSatelit rootfs archive and the exact X5M boot assets, require removable-media output, reject an internal eMMC target, and produce a manifest with hashes. Do not reuse the existing HDS USB allow-list until that implementation exists.
5. Keep vendor binary objects, firmware and TEE components outside the source commit unless their redistribution permission is confirmed. The build must fail clearly when a required file is absent; it must not silently make a partial image.
6. Preserve a non-destructive update path: no eMMC flashing, partition editing, multiboot installation, or recovery writes in the HDSatelit X5M variant.

## Build and hardware gates

Before publishing an image:

- BitBake must parse the HDSatelit distro and the X5M machine without missing recipes or incompatible overrides.
- The built rootfs must contain the required X5M modules and userspace packages, with a recorded module ABI report.
- The assembler must be tested against loop-backed image files and must reject eMMC device paths.
- The USB image must contain the correct X5M boot files and the receiver's matching DTB, with correct root UUID/PARTUUID handling.
- On the physical box, verify USB-only boot, root-device identity, GX1137 frontend detection and lock, demux/CA, Enigma2 playback, HDMI audio/video, remote/front display/network, clean reboot and shutdown.
- Confirm that Android on eMMC remains bootable and that no eMMC partition or contents were modified.

## Source references

- HD Satelit HK1 machine (USB/eMMC safety pattern): https://github.com/monea-software/hdsatelit-enigma2/blob/main/meta-local/conf/machine/hk1box.conf
- HD Satelit layer configuration: https://github.com/monea-software/hdsatelit-enigma2/blob/main/meta-local/conf/layer.conf
- HD Satelit image recipe: https://github.com/monea-software/hdsatelit-enigma2/blob/main/meta-local/recipes-local/images/hdsatelit-image.bb
- HD Satelit USB transport class: https://github.com/monea-software/hdsatelit-enigma2/blob/main/meta-local/classes/hds-usb-image.bbclass
- X5M machine definition: https://github.com/3bdlios/x5m-images/blob/main/meta-x5m/conf/machine/x5m.conf
- X5M layer README and missing inputs: https://github.com/3bdlios/x5m-images/blob/main/meta-x5m/README.md
- X5M drivers README: https://github.com/3bdlios/x5m-images/blob/main/drivers/README.md
- X5M OpenATV package builder: https://github.com/3bdlios/x5m-images/blob/main/packages/build.sh

## Status

This is a source audit and integration design, not a build result. No bootable image has been produced or tested by this audit.
