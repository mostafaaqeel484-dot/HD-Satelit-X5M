# X5M live receiver baseline — 2026-12-29

This note records a read-only inspection of the receiver used as the HD Satelit X5M
development reference. It is evidence from the running device, not a completed
BitBake build or a successful HD Satelit image boot.

## Board and software

| Item | Observed value |
|---|---|
| Device hostname | `amlx5m` |
| Image currently running | OpenATV 8.0.1 |
| Device-tree compatible | `s7d_s905x5m_bm201-4g`, `amlogic, s7d` |
| Kernel | `5.15.196`, aarch64, SMP PREEMPT |
| Python | `3.14.9` |
| Live flattened device tree | `/sys/firmware/fdt` |
| Live DTB size | `90,240` bytes |

The `/proc/device-tree/model` read returned no text in this session. The compatible
strings above were obtained from the device-tree compatible property and are the
authoritative board identifiers recorded here.

## Storage and current boot medium

The read-only `lsblk` output showed:

| Device | Reported size | Role / mount |
|---|---:|---|
| `mmcblk0` | 58.2G | internal eMMC device |
| `mmcblk0boot0` | 4 MiB | eMMC boot area |
| `mmcblk0boot1` | 4 MiB | eMMC boot area |
| `sda` | 7,651 MiB | removable USB device |
| `sda1` | 256 MiB | first USB partition |
| `sda2` | 64 MiB | second USB partition |
| `sda3` | 7,330 MiB | current root filesystem; also `/media/hdd` |

The current root filesystem is mounted from `sda3`, so this OpenATV reference
session is running from removable USB storage. No disk writes were performed
during this inspection.

### Packager geometry item to resolve

The current `image/hdsx5m-build-image.json` config defaults to a 128 MiB FAT
boot partition, while this working reference USB reports a 256 MiB first
partition followed by a 64 MiB second partition. The 64 MiB kernel partition
matches the packager design; the FAT size differs. Before calling the generated
layout an exact reproduction of the reference medium, compare the upstream
release image/partition geometry and decide whether the packager default should
be 256 MiB. Do not silently treat the observed geometry as proof of every
upstream release's layout.

## DVB modules observed loaded

The following names appeared in `lsmod`:

- `x5m_nim`
- `gx1137_x5m`
- `gtx_vtuner`
- `amlogic_dvb_demux`
- `gtx_vtuner_csa`
- `stream_input`

This confirms that the GX1137 bridge and related DVB modules are loaded in the
reference OpenATV session. It does not, by itself, prove frontend lock, stable
transport-stream reception, or successful tuning across all delivery systems.

## Implications for the HD Satelit X5M port

1. Keep the target at S905X5M / S7D, compatible with
   `s7d_s905x5m_bm201-4g`, and kernel ABI `5.15.196`.
2. Preserve the original `amlx5m` USB boot flow and the 64 MiB raw kernel
   partition; do not substitute X3/X4 boot assets or a different board DTB.
3. The exact live DTB was uploaded to the development branch and is staged at
   `work/x5m-input/dtb.img` (90,240 bytes). The CI workflow now validates its
   flattened-device-tree header, total size, and S7D compatibility string.
4. Keep the image build as regular-file creation only. Do not add a physical
   disk flashing step or an eMMC installation path.
5. Do not publish an installable `hdsatelit-x5m.img.zip` until the real DTB,
   BitBake rootfs, USB U-Boot discovery, boot/recovery flow, and hardware DVB
   operation have been validated.

## Privacy

Machine identifiers, MAC addresses, serial numbers, and other unique device
identifiers are intentionally excluded from this record.
