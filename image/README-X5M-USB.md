# HD Satelit X5M — removable USB boot image

## Capture the exact board DTB from the working X5M receiver

Before building a receiver-specific image, capture the live DTB from the same X5M
device that is already booting successfully. Do not use an X3/X4 DTB or another
X5M board's DTB.

Copy `tools/x5m-capture-board.sh` to `/tmp/x5m-capture-board.sh` on the receiver
(for example, using FTP), then run:

```sh
sh /tmp/x5m-capture-board.sh
```

The script reads `/sys/firmware/fdt` (or decompiles the live device tree if only
the filesystem tree is available), records the model/compatible strings and
kernel/module metadata, and writes `/tmp/x5m-board-capture.tar.gz`. It does not
write eMMC, change U-Boot variables, or alter partitions. Transfer that archive
to the build workspace; use its `dtb.img` as the `dtb` input in
`image/hdsx5m-build-image.json`.


This packager follows the original `amlx5m` S905X5M layout. It creates a regular disk-image
file and ZIP archive for a USB stick or SD card. It never opens a physical `/dev/sdX` device
and never writes to eMMC.

## Required build inputs

1. Build the HD Satelit root filesystem with `MACHINE=hdsx5m`. The default configuration
   expects:
   `tmp/deploy/images/hdsx5m/hdsatelit-image-hdsx5m*.tar.bz2`. The pattern must match exactly one rootfs archive.
2. Put the exact board's `dtb.img` at `work/x5m-input/dtb.img`. Use the DTB from the same
   working X5M receiver / its original X5M USB medium. Do not substitute an S905X3, X4, or
   another board's DTB.
3. The X5M boot kernel is downloaded automatically from the upstream `amlx5m 0.9.8` release
   when the configured local file is absent. The download is checked against the pinned
   SHA-256 in `hdsx5m-build-image.json`. A compatible local file may be supplied instead;
   the checksum and Android boot-image header are still validated.

The recovery image is derived from the same validated kernel image by changing only the two
load-address fields, exactly as the upstream amlx5m updater does. The boot-image SHA-1 id
does not cover those load-address header fields.

## Build the USB image

Install the host tools `sfdisk`, `dosfstools`, `mtools`, `e2fsprogs`, and `tar`, then run:

```sh
sudo python3 image/x5m-usb-image.py
```

The output is `dist/hdsatelit-x5m.img.zip`, plus the raw `.img` and a SHA-256 sidecar.
The target output must not exist already; move or remove an old output explicitly before
rebuilding.

## Resulting media layout

The live reference USB captured on 2026-12-29 reports an MBR/DOS table with
these exact boundaries: partition 1 starts at sector 2048 and is 524288 sectors
(256 MiB); partition 2 starts at sector 526336 and is 131072 sectors (64 MiB);
partition 3 starts at sector 657408. The default image configuration now uses
the same 256 MiB FAT partition and 64 MiB kernel partition. With 2048-sector
alignment, the packager therefore reproduces the observed first two partition
boundaries exactly.

| Partition | Format / label / MBR type | Purpose |
|---|---|---|
| 1 | FAT32 `AMLX5BOOT`, type `0x0C` | U-Boot script, DTB, boot-menu kernel and recovery |
| 2 | raw 64 MiB, type `0xDA` | kernel partition used by Enigma2 MultiBoot / ofgwrite |
| 3 | ext4 `AMLX5DATA`, type `0x83` | `linuxrootfs1` to `linuxrootfs4`, plus boot-system state |

The amlx5m initramfs grows partition 3 on first boot according to the size of the actual USB
device. When sufficient free space remains, the original `x5m-hdd` service creates optional
partition 4 (ext4 label `hdd`) for recordings/media. Smaller USB devices may have no partition
4, as in the upstream design.

## Safety / status

- The U-Boot script in the FAT partition does not call `saveenv`.
- The default build does not enable the opt-in U-Boot power-on autostart operation.
- The initramfs protects the internal eMMC block devices read-only before the boot menu runs.
- This is a USB/SD image only; no eMMC installer or eMMC update image is produced.
- Do not flash it to a receiver until the DTB, U-Boot USB discovery, recovery/fallback and
  complete hardware boot path have been checked on the exact X5M model.

The imported boot-system source and license provenance are recorded in
`boot/amlx5m/UPSTREAM-REVISION.txt`. The HD Satelit integration remains a port under test,
not a claim that the image has already been built or tested on hardware.
