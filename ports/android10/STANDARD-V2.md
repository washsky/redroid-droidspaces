# Android 10 ARM64 标准 v2

[下载镜像、SHA256 清单及配套运行时](https://github.com/washsky/redroid-droidspaces/releases/tag/android10-arm64-standard-v2) · [移植补丁](README.md) · [PDEM30 原始验收](PDEM30.md)

这是 Android 10 API 29 的 6 GiB ext4 容器镜像，默认使用 SwiftShader。适用于先验证 ARM64 宿主上 64/32 位双 Zygote 和默认权限启动。新实例的配置中省略整个 `privileged` 字段。宿主仍需具备运行 Droidspaces 的权限。该镜像不用于刷写手机分区。

## 校验与部署

在同一目录下载五个附件。预留至少 7 GiB 空间，解压到新目录。运行时源码压缩包对应 GPL-3.0 的 Droidspaces v7.3.0 加本目录补丁。

```sh
sha256sum -c RUNTIME_SHA256SUMS
sha256sum --ignore-missing -c SERVER_SHA256SUMS
zstd -d redroid10-arm64-droidspaces-standard-v2.img.zst
sha256sum -c SERVER_SHA256SUMS
```

1. 先确认 ARM32 兼容、BinderFS、ashmem、网络和 cgroup 条件。为实例选择未占用的名称、地址和端口。用本目录的 `make-software-config.py` 生成配置，例如 `python3 make-software-config.py r10demo 172.28.41.65 15635`。示例端口会转发容器 ADB，按需删除 port_forwards，避免对外暴露。检查生成的 rootfs_path。
2. 将解压镜像作为新实例的 rootfs.img，使用与宿主已有容器相符的属主、权限和文件标签。按配置独立创建 binder、hwbinder 和 vndbinder 三个节点，参考 [binderfs-add](../../src/probes/binderfs-add.c)。宿主重启后应检查节点是否需要重建。
3. 将附件 droidspaces-aarch64 单独保存并赋予执行权限。用 `DS_NO_PROXY=1 /绝对路径/droidspaces-aarch64 -C /绝对路径/container.config start` 启动。不要覆盖全局守护进程。核对实际运行的二进制，旧 daemon 可能接管命令。旧版 ARM32 set_tls 被拒绝时可见 app_process32、SIGSYS 和 syscall 983045，应先核实运行时。
4. 检查 sys.boot_completed=1、双 Zygote、system_server、ADB、应用、DNS 和 crash 日志。在 PDEM30 实测 PID 1 CapBnd 为 00000000bdacfffb，system_server CapEff 为 0000000004887c20，Seccomp=2。对照 nocaps 少四项能力，仍保留 SYS_ADMIN 和 SYS_PTRACE，UID 命名空间仍与宿主共享。

## 镜像版本与验收范围

旧版 v1 在低位权限掩码第 31 位为 1 时发生符号扩展，system_server 错误申请 WAKE_ALARM 和 BLOCK_SUSPEND，导致 capset 失败。v2 在 ZygoteInit 中分别做无符号转换。不要仅修改 v1 的配置来替代升级。

标准 v2 已在 PDEM30 上完成两次软件渲染启动。另在该设备的独立 Magisk 31.1 派生副本做了四次无 privileged 启动。后两次增加 API 29 Turnip KGSL HAL 和配套 init 配置，在 UID 1000、GID 1003 下完成 1024 项 Vulkan 计算，校验和 1578496。SurfaceFlinger 仍使用 SwiftShader。该派生副本、应用数据、Magisk、Turnip 实验驱动和宿主模块均不随标准镜像发布。

记录到的 netd TrafficController 挂载失败及 /sys/power 只读提示，在 nocaps 对照实例也出现过。网络连通不代表流量统计完整有效。普通应用 SU、Zygisk Next、LSPosed、硬件 EGL、硬件编解码和长期稳定性仍需单独验证。
