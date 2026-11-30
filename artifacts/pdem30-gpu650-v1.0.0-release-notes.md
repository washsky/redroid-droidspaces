# OPPO PDEM30 · Snapdragon 865 · Adreno 650 · Android 13 · Turnip/Mesa GPU Accelerated Redroid Runtime · v1.0.0

## Platform

- Host: OPPO PDEM30 / Qualcomm SM8250 / Snapdragon 865 / Android 12
- Guest: Redroid Android 13 / API 33 / arm64
- GPU: Adreno 650 / KGSL / Vulkan / Turnip / Mesa
- Runtime: Droidspaces 7.2.0

## Included configurations

- Primary container: redroid13pdem30-gpu650, 12 GiB RootFS, NAT 172.28.3.12, ADB forward 15622:5555.
- Independent clone: redroid13pdem30-gpu650-clone, 12 GiB RootFS, NAT 172.28.3.13, ADB forward 15623:5555.
- Separate RootFS, ext4 UUID, BinderFS contexts, NAT address and ADB forward for each instance.
- Both containers configured for Droidspaces autoboot, primary priority 10 and clone priority 20.

## Clone RootFS asset

- File: redroid13pdem30-gpu650-clone-rootfs-12g.img.gz
- Compressed size: 1459151434 bytes
- Compressed SHA256: b32dc16cb5d3b6b0dec055dfbf71c4524640bf23fcbcbcd88e5209fe68f6dd23
- Uncompressed size: 12,884,901,888 bytes (12 GiB)
- Uncompressed SHA256: cb717d964ecc65194bb73f026e57717668290c34cf0dc64748a9be6d9aaba89e

The package was freshly created from an offline snapshot of the stopped Clone RootFS after syncing the guest. It passed gzip -t. The decompressed image SHA256 matches the source RootFS on the PDEM30 host.

The owner removed the sensitive primary ADB connection record 192.168.2.141:15622 before repackaging. The Clone's independent ADB forwarding 192.168.2.141:15623 -> 172.28.3.13:5555/tcp was preserved and verified after restart. No Clone guest app data was cleared during repackaging.

MT Manager is included in the Clone as package bin.mt.plus, version 2.26.11. Its guest app data was preserved in the snapshot (approximately 3.2 MiB in /data/user/0 and 556 KiB in /data/user_de/0).

## Validation

- Android 13 boot completion on both instances.
- Adreno 650 Turnip renderer on both instances.
- GPU draw: 120 frames passed.
- AHardwareBuffer import/release: 128 frames passed.
- QTI AVC and HEVC encoder/decoder smoke tests passed.
- Ordinary app UID storage, DNS and HTTPS test passed.
- Both 12 GiB ext4 filesystems passed offline read-only checks.
- Both containers passed 128 MiB write/read verification.
- Droidspaces autoboot service started both containers with 0 failures.

See PDEM30_GPU650_CLONE_RELEASE.md and evidence/2026-11-30-pdem30-gpu650-clone/ in the source branch for detailed configuration and test logs.
