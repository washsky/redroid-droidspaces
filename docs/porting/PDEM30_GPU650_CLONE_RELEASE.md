# PDEM30 Adreno 650 dual-container release

## Target and release identity

- Host: OPPO PDEM30 / Qualcomm SM8250 / Android 12 / Linux 4.19.157-perf+
- Guest: Redroid Android 13 / API 33 / arm64
- Runtime: Droidspaces 7.2.0
- GPU: Adreno 650 / KGSL / Turnip / Mesa 27.0.0-devel
- Release tag: pdem30-gpu650-v1.0.0
- Annotated release title: **OPPO PDEM30 · Snapdragon 865 · Adreno 650 · Android 13 · Turnip/Mesa GPU Accelerated Redroid Runtime · v1.0.0**

## Container instances

| Setting | Primary | Independent clone |
|---|---|---|
| Name | redroid13pdem30-gpu650 | redroid13pdem30-gpu650-clone |
| Rootfs | Containers/redroid13pdem30-gpu650/rootfs.img | Containers/redroid13pdem30-gpu650-clone/rootfs.img |
| NAT address | 172.28.3.12 | 172.28.3.13 |
| Host ADB forward | 15622 -> 5555/tcp | 15623 -> 5555/tcp |
| BinderFS | pdem30-gpu650-{binder,hwbinder,vndbinder} | pdem30-gpu650-clone-{binder,hwbinder,vndbinder} |
| Autoboot priority | 10 | 20 |
| Memory limit | 2.5 GiB | 2.5 GiB |
| Privilege | nocaps | nocaps |
| Sandboxing | enabled | enabled |
| SELinux permissive | disabled | disabled |

The clone is a stopped, consistent copy of the primary ext4 rootfs, then assigned its own ext4 UUID and label (ARM64CLONE). Each instance mounts a different rootfs and has separate BinderFS contexts, Droidspaces UUID, NAT address and ADB port. Both share the physical Adreno 650 and Qualcomm Codec2 hardware, as intended.

## Autoboot

Both configs set run_at_boot=1. The primary uses priority 10 and the clone priority 20. The host Magisk service.d/pdem30-binderfs-service.sh now restores six existing primary/base nodes and three clone nodes before the Droidspaces boot service runs.

The exact Droidspaces Magisk service.sh path was exercised with both containers stopped. It started the primary first and the clone second:

    SUCCESS: redroid13pdem30-gpu650
    SUCCESS: redroid13pdem30-gpu650-clone
    Autoboot complete: 2 started | 0 failed

This validates the boot-service logic without forcing another physical-device reboot. A future real host reboot is still the final persistence check.

## Clone smoke tests

The two containers were running simultaneously during the clone test. The clone reached sys.boot_completed=1 and reported the same ANGLE / Vulkan / Turnip Adreno 650 renderer as the primary.

- Ordinary app UID 10077: private storage and SharedMemory passed; DNS resolved; HTTPS returned 200 using TLS_AES_128_GCM_SHA256.
- GPU draw: 120 frames at 720x1136, GPU_DRAW=PASS.
- AHardwareBuffer import/release: 128 frames, AHB_IMPORT_RELEASE=PASS; Java close path also passed.
- QTI AVC encoder: 30 frames, pass.
- QTI HEVC encoder: 30 frames, pass.
- QTI AVC decoder: 30 frames, pass.
- QTI HEVC decoder: 30 frames, pass.
- Temporary lab.arm13.probe and lab.arm13.gpuprobe test packages were uninstalled from both instances after validation.

Evidence is in evidence/2026-11-30-pdem30-gpu650-clone/.

## Identity and privacy notes

The clone is intentionally derived from the primary's stateful rootfs, not a factory-reset image. Its Android secure ID was inherited from the primary and is not recorded in this repository.

The owner requested publication of the Clone image after removing the sensitive primary ADB connection record 192.168.2.141:15622. A read-only scan of the Clone guest /data, /data/user, /data/user_de, and /data/media did not find either exact ADB endpoint string. The Clone's independent host port-forward remains configured as 15623:5555/tcp (192.168.2.141:15623 from the workstation). The primary endpoint is not substituted for or used as the Clone endpoint.

MT Manager is a host-side application and is not part of this guest RootFS package. Its host-side app data was not modified. Existing guest app data in the cloned RootFS was preserved; no guest package was asserted to be MT Manager.

The owner explicitly requested public release of this Clone RootFS. The raw image is excluded from Git and is distributed as a separately checksummed GitHub Release asset.

Prepared public asset: redroid13pdem30-gpu650-clone-rootfs-12g.img.gz (1,393,054,479 bytes; SHA256 dd9d56e391b46ede549989155fc0ba02439a276fb95e541af20b88fb133b4a66). Decompressed 12 GiB image SHA256: 8c4a98a9254d253cc84b1f62b71d1b5410e5371af6f1471fd7aa5344c750c864. GZIP integrity and decompressed SHA256 both passed.
## Storage

The final image size is 12 GiB per instance. Both rootfs files were expanded offline from 6 GiB using independent pre-expansion backups, e2fsck, truncate, resize2fs, and post-expansion read-only filesystem checks. Both guests now report 12 GiB total, 1.8 GiB used, and 10 GiB available. Each accepted a 128 MiB write/read test. Backup hashes and filesystem geometry are recorded in the release evidence.

## Rollback

- The primary retains the pre-GPU checkpoint under /data/local/Droidspaces/rollback/redroid13pdem30-gpu650-pre-gpu-20261130/.
- Each 6 GiB pre-expansion image is retained independently before the corresponding 12 GiB expansion.
- Do not overwrite either running rootfs or remove the backups as part of routine operation.
