# HD Satelit X5M driver and startup integration

Target: S905X5M / S7D BM201, Linux 5.15.196, removable USB/SD root filesystem.

## Audio
- `x5m-audio-compat` maps the first ALSA playback node to the HDMI-wired TDM-C device and installs the udev rule.
- `gtx-dreamaudiod_1.0.bbappend` applies the X5M HDMI audio-source selection before compilation.
- `x5m-base-extras` builds the audio-route and GE2D capture interposers from source.
- The aio-grab wrapper preloads `libx5m-grab.so` only for screenshot capture.

## Video and screenshots
- `x5m-video.tgz` is not unpacked blindly. Only six files required by `x5m-video-init.py` are extracted, each checked against its pinned SHA-256.
- `x5m-video-firmware` installs the verified files under `/usr/lib/x5m/tee`; the S05 service loads them through the TEE before Enigma2 starts.
- The screenshot wrapper runs upstream `grab.real` with the X5M GE2D compatibility library preloaded.

## Wi-Fi
- The udev rule powers `/sys/class/aml_wifi/power` when the platform device appears or changes.
- The S25 fallback service retries power-on, waits for the wireless netdev and best-effort loads the available `rtl88x2cs` / `88x2cs` module name.
- It does not force the interface up or create a connection; the saved network profile remains under Enigma2/network management.

## GX1137 tuner
- The S81 service runs `/usr/sbin/x5m-tuner start` before Enigma2.
- The script loads `gx1137_x5m`, validates the frontend ioctl name, loads `x5m_nim`, and applies BM201 demux mapping when the sysfs controls exist.
- Optional demux control failures are logged rather than aborting startup after frontend detection.

## Saved tuner settings and last channel
No competing backup file is needed; the existing HD Satelit Enigma2 code already owns this state:
- `Components/NimManager.py` serializes `config.Nims`, including DiSEqC/positioner settings.
- `Components/HdsCanalTinut.py` persists the last user-selected TV/radio service after it has remained on screen for 60 seconds.
- `Components/HdsPaznic.py` periodically flushes confirmed settings to `/etc/enigma2/settings`, preserving last-channel values maintained by `HdsCanalTinut.py`.
- The USB root filesystem keeps the settings persistent; `amlx5m-sync` syncs filesystems and requests a clean read-only remount on shutdown/reboot.

## Existing DTB and assets
- The image build continues using the existing `work/x5m-input/dtb.img` input unchanged; it is not a newly integrated asset.
- `x5m-audio.tgz` is listed and hashed in CI for review; it is not overlaid on top of the source-built audio components.
- A rootfs post-process gate fails the image if Wi-Fi, tuner, audio, video-TEE or screenshot components are missing.
