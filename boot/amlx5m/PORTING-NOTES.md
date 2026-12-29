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
  OE-Alliance 6.0 SC2/Amlogic SD base, with the X5M kernel/media revisions pinned and the
  `x5m` machine override enabled. The recipe is now an explicit dependency of the image.
- `meta-local/classes/x5m-images.bbclass`: the original X5M tar-rootfs image class,
  including the X5M name check and PAM fix.
- `meta-local/recipes-local/amlx5m/amlx5m-boot-system.bb`: packages the original Enigma2
  X5M Boot plugin, support modules, checked updater, startup/recovery services and artwork.
- The original learned-remote flow is packaged too: `x5m-ir-keymap`, its udev rule and
  `ir-wakeup.py`; the deep-standby wake helper calls the matching X5M wake module.
- `x5m-cpufreq` is installed at the original runlevel, and the original
  `x5m-audio-compat` package supplies the initial HDMI audio routing and ALSA compatibility.
- The OE-Alliance 6.0 Amlogic kernel already carries the common SC2 demux, HDMI colour/PHY
  and S7D second-picture changes. The port adds the missing X5M-specific kernel patch
  `0103-drivers-x5m-display-and-proc-stb.patch` through the dynamic `amlogic-layer`
  append, plus the X5M-only non-DT source-name rewrite. The patch exposes Enigma2 OSD scaling,
  /proc/stb values, S905X5M chipset/boxtype identification and stable DVB adapter ordering.
- `meta-local/recipes-local/x5m-open-kmods/`: a separate Kbuild recipe for the public
  `x5m_display`, `x5m_seckey`, `x5m_ir_wakeup` and `x5m_nim` modules. The recipe
  deliberately excludes the private GX1137 core object, so these independent modules can be
  built and checked separately.
- `meta-local/recipes-local/x5m-gx1137-prebuilt/`: fetches only the upstream
  `gx1137_x5m.ko` from the pinned X5M feed, verifies its SHA-256 and exact 5.15.196 vermagic,
  and compares its imported symbol CRCs with the HD Satelit kernel's `Module.symvers`.
  Its 21 imported symbol CRCs have now passed against the full pinned OE-A kernel build; the
  package is included in the X5M image, while module loading remains behind the manual DTB/frontend check.
- `/usr/sbin/x5m-tuner` is supplied as a manual validation command only; it is not registered
  for automatic startup. It verifies the real frontend name before attaching the NIM metadata
  module and setting demux sources. Enable it only after the correct board DTB is established.
- `meta-local/recipes-local/x5m-frontpanel/`: Android-read-only GPIO discovery, front-panel
  startup service and the Enigma2 channel-name/clock display plugin.
- `meta-local/recipes-local/x5m-ca/`: the SC2/BISS compatibility library and softcam
  integration script; it depends on the open seckey module package. The GPL-3 attribution
  helper from the upstream CA recipe is intentionally not linked into the GPL-2 library.
- `meta-local/recipes-local/x5m-base-extras/`: builds the original open HDMI audio-route
  and GE2D screenshot helper libraries and installs the optional timeshift EIT compatibility
  plugin. It intentionally excludes the unpublished `libx5m-record-route.so` and signed
  video/TEE assets; those are not silently replaced with unrelated binaries.
- `image/x5m-usb-image.py`: creates a regular USB/SD disk-image file with the original
  FAT boot partition, raw 64 MiB kernel partition, ext4 slot-data partition and STARTUP
  records. It does not open physical block devices.
- `image/hdsx5m-build-image.json` and `image/README-X5M-USB.md`: pinned boot-kernel
  download, per-board DTB input and image build instructions.
- `boot/amlx5m-platform/`: original X5M Enigma2 control scripts and boot-menu artwork.
  The X5M Boot plugin retains the matching upstream save-state variable and is covered by
  the syntax/configuration checks.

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

The GitHub Actions checks have passed, including an end-to-end synthetic USB disk-image
build with a temporary rootfs, kernel and DTB. They also check the machine/profile/package
wiring, shell/Python syntax, the CA/audio/grab C source syntax and patch-file format. This is
not a BitBake build and does not verify that the kernel patch applies to the pinned source
or that the receiver boot chain works.

The image has **not** yet been built or tested on the physical receiver. The exact-board
`dtb.img` must be supplied from the working X5M device/media; do not substitute an X3, X4,
or another board DTB.

The four public X5M modules are included in a dedicated recipe and compile cleanly against the
pinned OE-A kernel. The upstream GX1137 module from the published OpenATV X5M feed has a
verified SHA-256 and vermagic; all 21 imported symbol CRCs match the full pinned OE-A
`Module.symvers`, so it is now included in the image package set.
The GX1137 core object remains unavailable in the public source tree, so this is a pinned
prebuilt rather than a source build. The tuner-start command is manual until the exact receiver
DTB and frontend have been checked. Six video/TEE/supplicant/loader files and the prebuilt
record-route library also remain unavailable in the public source tree. The original Enigma2
box-name patch and OE-Alliance branding/remote append files remain outstanding. Do not
substitute unrelated modules or firmware.

Remaining validation includes a real BitBake build, exact-board USB U-Boot discovery, partition
growth, Enigma2 start confirmation, Android fallback, three-failure recovery, boot-image update
rollback, GX1137 operation and Android preservation. Do not publish an installable image until
those checks pass.
