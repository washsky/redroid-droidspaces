# PDEM30 上的 Android 10 验收

2026-12-12 11:46 CST 只读复核。部署记录显示写入前的原始镜像 SHA256 与 [candidate.sha256](candidate.sha256) 一致，首次启动、DNS 和外网通过。运行后的可写分区已有变化，本次复核只比对运行时和两个 init 包装器，未重算整盘哈希。

## v1 实测基线（nocaps）

- PDEM30 / OP4A7A，内核 4.19.157-perf+，宿主 SELinux Enforcing。
- redroid10pdem30 独立实例，配置 privileged=nocaps、allow_sandboxing=1、enable_gpu_mode=0、custom_init=/init.droidspaces。
- 独立 v7.3.0 ARM64 文件 SHA256 为 `77932eb15c4fe89a4770e6de3b447b7c2371a503e5fa310f98c41133143c6001`，与本地构建一致。
- /init.droidspaces 与 /system/bin/init.droidspaces 的 SHA256 均为 `e29c893f9244e08e7c8c89c79ca3411392cf2a3ca734d85f165946358ff45013`，与打包记录一致。容器标记 R10CT1。
- 宿主 PID 20825 对应容器 PID 1，cgroup 为 /droidspaces/redroid10pdem30。Seccomp=2，NoNewPrivs=0，uid_map 为 0 0 4294967295。没有独立 UID 映射。
- cap_last_cap=37，CapPrm、CapEff、CapBnd 均为 `0000001abdacffff`，CapInh 和 CapAmb 为零。38 项中保留 29 项，缺少 SYS_MODULE、SYS_RAWIO、SYS_PACCT、SYS_BOOT、SYS_TIME、AUDIT_CONTROL、MAC_OVERRIDE、SYSLOG、AUDIT_READ，符合包装器预期。此数据仅描述 PID 1。
- 容器 ADB 端口 15625。Android 10 / API 29，sys.boot_completed=1。zygote64、zygote、system_server、adbd、SurfaceFlinger、lmkd 和 vendor.wifi_hal_legacy 均运行。渲染为 SwiftShader，有 /dev/ashmem，sys.use_memfd=false。

## v2 默认权限模式（2026-12-12）

在独立实例 r10std1212 上对照。首次使用原版 v1 干净镜像，除实例身份、路径、网络及 Binder 节点外，唯一配置变更是省略 privileged。PID 1 的权限上限降至 25 项，system_server 仍申请 0x1804887c20，Zygote.cpp 的 capset 失败后反复退出。已停止这次测试并保留失败记录。

ZygoteInit.java 将有符号低 32 位强转为 long 时，位 31 使高位全部变为 1，误保留了 WAKE_ALARM 和 BLOCK_SUSPEND。v2 先用 Integer.toUnsignedLong 转换两段数据再拼接。没有扩大权限或忽略 capset 错误。用 test-zygote-mask.py 加上 ZygoteInit.java 文件路径可在 JDK 上运行回归测试。v1 复现失败，v2 通过两组真机值与 384 个逐位测试。

保持测试配置和运行时不变，换用 [v2 镜像](standard-v2.sha256)。解压后上机校验，系统启动后再次比对 framework.jar 与 Ubuntu20 构建产物。两次结果如下。

| 项目 | 空数据首次启动 | 正常停止后再启动 |
| --- | --- | --- |
| 宿主上的 init PID | 23062 | 27096 |
| 容器内 system_server PID | 205 | 202 |
| sys.boot_completed | 1 | 1 |
| PID 1 CapEff 和 CapBnd | 00000000bdacfffb | 00000000bdacfffb |
| system_server CapEff | 0000000004887c20 | 0000000004887c20 |
| Wi-Fi HAL CapEff | 0000000000003000 | 0000000000003000 |
| 双 zygote、adbd、lmkd、Wi-Fi HAL | 运行 | 运行 |
| 打开设置、解析域名和公网 ping | 通过 | 通过 |
| 检查时 crash 缓冲区行数 | 0 | 0 |

宿主 boot ID 未变，SELinux Enforcing，PID 1 Seccomp=2，内存上限实测 2147483648 字节。相比 v1 nocaps 再去掉 DAC_READ_SEARCH、MAC_ADMIN、WAKE_ALARM、BLOCK_SUSPEND。仍含 SYS_ADMIN 和 SYS_PTRACE，未隔离 UID 命名空间。宿主中其他实例的 init PID 与 cgroup 未变。复查的内核日志中没有发现 panic、Oops、CFI failure 或 scheduling while atomic。另两个 Android 13 实例的 Wi-Fi HAL 报错不可归入此实例。

仍有 init 脚本对 pid_max、sched_schedstats 和 /sys/power 下节点的写入或权限修改被只读挂载拒绝。宿主 pid_max 保持 32768。没有为此放宽挂载权限。未验证长期稳定性、GPU、硬件编解码、memfd 回退、Zygisk Next 或 LSPosed。

## 复测和回退

- 使用独立 v7.3.0 候选运行时并设置 DS_NO_PROXY=1。初始配置由 python3 make-software-config.py r10std1212 172.28.41.52 15626 生成。该命令只打印配置，每次会分配新 UUID。不要覆盖已运行实例。需要已有 ashmem、独立的三个同名前缀 BinderFS 节点、空闲地址及端口。自动启动关闭。
- PDEM30 端口 15626 转到新容器 5555，Debian 本地 15627 转到手机 15626。原 v1 实例 redroid10pdem30 继续使用本地 15625。只在独立实例中测试，回退时可以直接使用原实例。
- 公开版本请使用 [Standard v2](STANDARD-V2.md) 的校验清单。
