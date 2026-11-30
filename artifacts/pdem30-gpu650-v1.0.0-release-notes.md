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
- Compressed size: 1,393,054,479 bytes
- Compressed SHA256: dd9d56e391b46ede549989155fc0ba02439a276fb95e541af20b88fb133b4a66
- Uncompressed size: 12,884,901,888 bytes (12 GiB)
- Uncompressed SHA256: 8c4a98a9254d253cc84b1f62b71d1b5410e5371af6f1471fd7aa5344c750c864

The archive passed gzip -t. The decompressed image SHA256 was independently matched against the source RootFS on the PDEM30 host.

The requested cleanup target is the primary ADB connection record 192.168.2.141:15622. The Clone uses and retains its own independent forward 192.168.2.141:15623 -> 172.28.3.13:5555/tcp. Read-only scans of the Clone guest data did not find either exact endpoint string; the Clone forwarding configuration remains intact. MT Manager is host-side, is not included in this guest RootFS package, and its host data was not modified. Existing guest app data was preserved. The owner explicitly requested public release of this Clone RootFS.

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
