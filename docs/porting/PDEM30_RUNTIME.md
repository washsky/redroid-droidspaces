# OPPO PDEM30 / SM8250：ReDroid 13 运行记录

> 记录日期：2026-11-29 至 2026-11-30。本文记录实际设备运行环境和用户态适配，不包含内核源码修改、编译或刷写教程。PDEM30 是独立实例，不覆盖项目中 SM8475 的既有验收记录。

## 1. 适用范围与证据等级

目标设备身份以用户确认值为准：

| 属性 | 确认值 |
|---|---|
| 宿主设备 | OPPO PDEM30 |
| SoC / platform | Qualcomm SM8250 / `kona` |
| `soc_id` | `356` |
| GPU | Adreno 650 |
| 宿主 Android | Android 12 / API 31 |
| ReDroid | Android 13 / API 33 / arm64 |
| 实际候选容器 | `redroid13pdem30-gpu650` |

文中区分三类证据：

- **实机当前状态**：2026-11-30 通过 ADB 对 PDEM30 宿主和该 ReDroid 候选进行只读查询。
- **冷启动验收记录**：2026-11-29 对独立 `redroid13pdem30-gpu650` 候选完成的网络、Magisk、Codec2、scrcpy 测试。
- **历史回归记录**：较早的 2026-11-26 内核运行测试，只用于说明曾验证的内核功能，不等同于对当前 #11 镜像逐项重测。

不要把其他平台的 `SM8475`、Adreno 730、API 35 或 cgroup-BPF UID 冲突结论移植成 PDEM30 的实测事实。

## 2. 宿主内核运行环境

### 2.1 当前实际运行版本

2026-11-30 在设备上读取到：

```text
Linux localhost 4.19.157-perf+ #11 SMP PREEMPT Sat Nov 28 23:30:00 CST 2026 aarch64
```

`/proc/version` 显示该内核由 Android Clang 11.0.5 / LLD 11.0.5 工具链构建。这里仅记录正在运行的内核身份，不提供或推导编译流程。

2026-11-29 的 #11 永久启动验证记录了启动完成、BinderFS 挂载和 zygote、surfaceflinger、audioserver 正常运行。当前再次读取到 `sys.boot_completed=1`，`/dev/binderfs` 挂载行为 `binder`，并且宿主 Wi-Fi 上行接口为 `wlan0`。#11 是 PDEM30 当前运行基线；不要再把 #9 的历史实验状态写作当前状态。

### 2.2 已从当前运行内核配置确认的功能

设备开放 `/proc/config.gz`，读取到以下配置项。`=y` 表示编入当前运行内核，不代表每个功能都已被 Droidspaces 暴露给容器或在本次候选中启用。

| 子系统 | 当前配置 / 运行观察 | 适配意义与边界 |
|---|---|---|
| Binder | `CONFIG_ANDROID_BINDER_IPC=y`、`CONFIG_ANDROID_BINDERFS=y`；BinderFS 挂载于 `/dev/binderfs` | 可由 BinderFS 为不同容器建立独立 Binder context，再 bind 到容器 `/dev`；不能复制其他容器的 Binder 节点 |
| Ashmem | `CONFIG_ASHMEM=y`，宿主 `/dev/ashmem` 存在 | 旧 Android 共享内存接口可用；仍需按容器配置传入节点 |
| ION / DMA-BUF | `CONFIG_ION=y`、`CONFIG_DMA_SHARED_BUFFER=y`，宿主 `/dev/ion` 存在 | 当前 Qualcomm 用户态依赖 ION 和 DMA-BUF core；ION system/carveout/chunk/CMA heap 后端未启用，不能推断存在标准 ION heaps |
| DMA-BUF heap | 未发现 `CONFIG_DMABUF_HEAPS` / `CONFIG_DMA_HEAPS`，宿主 `/dev/dma_heap` 不存在 | 不要因 DMA-BUF core 存在就推断 Android DMA-BUF heap 接口存在 |
| GPU | `CONFIG_QCOM_KGSL=y`、`CONFIG_QCOM_KGSL_IOMMU=y`，宿主 `/dev/kgsl-3d0` 存在 | SM8250 使用 KGSL 路径；不能套用其他 SoC 的 DRM render-node 假设 |
| Codec 设备 | 候选内存在 `/dev/video32`、`/dev/video33` | QTI V4L2 Codec2 使用这两个节点；容器权限由专门 init rc 管理 |
| cgroup | `CONFIG_CGROUPS`、`MEMCG`、`CGROUP_PIDS`、`CGROUP_DEVICE`、`CGROUP_BPF`、`CPUSETS`、`CGROUP_SCHED` 等启用 | 宿主为 hybrid cgroup 布局，不是纯 v2 |
| cgroup v1 | 当前挂载包含 `cpu`、`cpuset`、`memory` 控制器，路径包括 `/dev/cpuctl`、`/dev/cpuset`、`/dev/memcg` | 容器/Codec2 服务的 CPU、cpuset、内存约束仍需按实际挂载检查 |
| cgroup v2 | `/sys/fs/cgroup` 为 cgroup2；当前 `cgroup.controllers` 只报告 `pids` | 不要假定 v2 下也有 cpu、memory 或 cpuset controller |
| BPF | `CONFIG_BPF=y`、`BPF_SYSCALL=y`、`BPF_JIT=y`、`BPF_JIT_ALWAYS_ON=y`、`CGROUP_BPF=y`、`NET_CLS_BPF=y` | 内核具备 BPF/cgroup-BPF 能力；本次 PDEM30 候选没有证明宿主具体 attach 的程序/map，也没有证据证明发生了 UID 冲突 |
| Namespace | `CONFIG_NAMESPACES`、`UTS_NS`、`IPC_NS`、`USER_NS`、`PID_NS`、`NET_NS` 启用 | 具备相应内核能力不等于容器已获得 UID/GID 映射 |
| Seccomp | `CONFIG_SECCOMP=y`、`CONFIG_SECCOMP_FILTER=y` | 容器仍受 Droidspaces jail mask / seccomp 配置约束 |
| 网络 | `NETFILTER`、`NF_CONNTRACK`、`NF_NAT`、IPv4/IPv6 xtables、`BRIDGE_NETFILTER`、`VETH` 启用 | 支持 Droidspaces NAT、conntrack、bridge/veth 路径；当前宿主 `net.ipv4.ip_forward=1` |
| 文件系统 | `OVERLAY_FS`、`FUSE_FS`、`TMPFS`、`EXT4_FS` 启用 | 内核具备 overlay/fuse 支持；是否挂载仍应看当前容器 mount table |
| PSI | `CONFIG_PSI=y` | 可提供压力指标能力，不代表本次已建立持续 PSI 监控 |
| SELinux | `CONFIG_SECURITY_SELINUX=y`；宿主 `getenforce` 为 `Enforcing` | 宿主保持 Enforcing；不能用容器内部的 `getenforce` 结果代替宿主状态 |

补充：当前 `CONFIG_NF_TABLES=y`，但 nftables 的 IPv4/IPv6/bridge 等协议 family 并未全部启用；本次已核实的 NAT 配置路径是 iptables/xtables。`CONFIG_ANDROID_BINDER_DEVICES` 为 `binder,hwbinder,vndbinder`，容器实际节点仍由 BinderFS 实例创建并单独 bind。

### 2.3 BinderFS、设备节点与回归注意事项

当前宿主 BinderFS mount 行为：

```text
binder /dev/binderfs binder rw,relatime,max=1048576,stats=global 0 0
```

GPU650 候选的配置为其单独指定 `pdem30-gpu650-binder`、`pdem30-gpu650-hwbinder`、`pdem30-gpu650-vndbinder` 三个 BinderFS 节点，并分别映射到容器 `/dev/binder`、`/dev/hwbinder`、`/dev/vndbinder`。配置记录了这些源路径，但本次没有单独保存成功 `BINDER_CTL_ADD` 和 BinderFS 子节点 ioctl/listing 的证据；不能把配置行当作独立 ioctl 验收。

历史 #9 的 BinderFS 实验曾出现 `binderfs_evict_inode` 引发的 refcount underflow 关机 panic。后续 #11 源码修正了 `binderfs_binder_ctl_create` 中 device ref 初始化，并已成功启动、挂载 BinderFS；但没有保存 #11 修复后专门验证 BinderFS teardown 的多轮关机测试。不能将 #9 的 panic 当成当前 #11 的已知故障，也不应省略后续多轮冷启动/停止回归。

当前没有发现 `/dev/dma_heap`。ION、DMA-BUF core 和 KGSL 节点存在，不等于 Android DMA-BUF heap 接口也存在。候选中观察到 `/dev/ion`、`/dev/kgsl-3d0`、`/dev/video32`、`/dev/video33`；不要通过随意改权限或伪造节点解决 Codec2 问题。

### 2.4 手机重启后的 BinderFS 命名节点恢复

2026-11-30 对 PDEM30 重启后的宿主做 root 只读检查，发现：

- BinderFS 仍挂载在 `/dev/binderfs`，`binder-control`、默认 `binder`、`hwbinder`、`vndbinder` 均存在。
- 缺失的是 Droidspaces 容器配置引用的**自定义命名节点**，不是 BinderFS 文件系统本身。
- GPU650 配置引用 `/dev/binderfs/pdem30-gpu650-{binder,hwbinder,vndbinder}`；稳定基础容器引用 `/dev/binderfs/pdem30-{binder,hwbinder,vndbinder}`。这些名字在宿主重启后不会自动重建。

用针对当前 SM8250 4.19 UAPI 的静态 AArch64 helper 执行 `BINDER_CTL_ADD`，恢复了六个独立 Binder context：

| 容器 | BinderFS 节点 | 实际设备号 |
|---|---|---|
| GPU650 | `pdem30-gpu650-binder` / `hwbinder` / `vndbinder` | major 486，minor 4 / 5 / 6 |
| 稳定基础容器 | `pdem30-binder` / `hwbinder` / `vndbinder` | major 486，minor 7 / 8 / 9 |

默认节点仍是 major 486、minor 1 / 2 / 3；`binder-control` 为 minor 0。helper 的 `binderfs_device.major` UAPI 字段只有 `__u8`，因此 helper 打印的 major 字段会截断成 230；**以 BinderFS 实际创建的字符设备 `stat/ls` 结果为准**，当前真实 major 是 486。helper 不自行 `mknod`，而是由内核创建设备节点后再 chmod 0666。

已安装宿主 Magisk `service.d` 持久化脚本：

- 仓库源：`scripts/pdem30-binderfs-service.sh`。
- 安装器：`scripts/deploy-pdem30-binderfs-service.sh`。
- 宿主 helper：`/data/adb/arm13-binderfs-add-pdem30`，SHA256 `181c7faed6c75da26b350513180fa53339a64d9825ab9fea30d6f6f82bfcc403`。
- 开机脚本：`/data/adb/service.d/pdem30-binderfs-service.sh`。
- 日志：`/data/adb/pdem30-binderfs-service.log`。

脚本等待宿主 init 挂载 `/dev/binderfs` 并出现 `binder-control`，校验 helper 哈希，再仅补建缺失的六个命名节点；已有字符设备只校正权限，遇到同名非字符路径则失败退出。它**不自行 mount BinderFS、不删除节点、不触碰其它 BinderFS 实例**。部署后已手动执行两次，第二次六个节点全部报告 `EXISTS`，证明脚本幂等。

部署命令（复用现有二进制，不需要重新编译内核或 AOSP）：

```bash
ADB_SERIAL=fc87f480 scripts/deploy-pdem30-binderfs-service.sh \\
  /path/to/binderfs_create_pdem30
```

**验收边界：** 本次已验证部署脚本、手动执行、节点实际设备号/权限和幂等性；安装持久化脚本后没有再次重启手机。因此“下一次宿主开机时 Magisk 确实自动执行该 service.d 脚本”仍需在下一次计划内重启后确认，不能提前标记为 reboot-pass。当前 GPU650 容器已经运行，不要为了本次验收主动重启手机。

### 2.5 cgroup、namespace 与隔离边界

当前宿主是 hybrid cgroup：v1 提供 cpu/cpuset/memory，v2 当前仅暴露 pids controller。不能仅凭存在 `/sys/fs/cgroup` 就按完整 cgroup v2 配置 Droidspaces。

GPU650 候选配置使用 `allow_sandboxing=1`，但这只允许相应 sandbox/namespace 行为，不会自动创建非特权 user namespace，也不会自动把容器 UID 映射到不同宿主 UID。当前项目文档记录的 `privileged=nocaps` 和 custom init capability drop 也不等价于非特权 UID 映射。

2026-11-26 的较早 PDEM30 RAM-only 运行回归曾通过 mount/UTS/IPC/PID/user/net namespace、veth/bridge、IPv4/IPv6 NAT、OverlayFS copy-up、cgroup v1/v2 生命周期等 16 项检查（PASS=16、FAIL=0）。这是较早运行测试的证据，不应描述成 2026-11-29 #11 镜像上的完整复测。

## 3. Droidspaces GPU650 候选配置

当前记录的候选为 `redroid13pdem30-gpu650`，不是另一份基础候选 `redroid13pdem30`。两者地址不同，不要混用。

| 参数 | GPU650 候选实际值 |
|---|---|
| `net_mode` | `nat` |
| `upstream_interfaces` | `wlan0` |
| `static_nat_ip` | `172.28.3.12` |
| `disable_ipv6` | `1` |
| `enable_gpu_mode` | `1` |
| `enable_hw_access` | `0` |
| `selinux_permissive` | `0` |
| `allow_sandboxing` | `1` |
| `privileged` | `nocaps` |
| `custom_init` | `/init.arm13-caps` |
| `memory_limit` | `2684354560` bytes（2.5 GiB） |
| `allow_swap` | `0` |
| `force_cgroupv1` | `0` |
| `port_forwards` | `15622:5555/tcp`（仅候选 ADB 转发） |
| rootfs | 独立 6 GiB sparse image |

候选内 Android 13 / API 33，`ro.hardware.egl=angle`、`ro.hardware.vulkan=pastel`。容器 eth0 为 `172.28.3.12/16`，网关 `172.28.0.1`。基础候选曾使用 `172.28.41.50`，不是本 GPU650 候选地址。

`enable_gpu_mode=1` 和 KGSL 节点存在并不代表所有 Surface/GraphicBuffer 格式均已验证；当前 scrcpy/Codec2 验收范围见后文。

## 4. 网络与应用 UID：PDEM30 实测结论

### 4.1 NAT 路径

候选使用 Droidspaces NAT，经宿主 `wlan0` 上行。ReDroid 不需要自行关联 Wi-Fi。候选 eth0 使用 `172.28.3.12/16`，默认网关 `172.28.0.1`，DNS 为 `1.1.1.1` 和 `8.8.8.8`。Android ConnectivityService 将默认网络识别为 Ethernet，状态 `CONNECTED`，能力包含 `INTERNET`、`VALIDATED`、`TRUSTED`。没有为该候选配置独立 HTTP proxy。

`15622:5555/tcp` 是 ADB 端口转发，不是普通应用出网所依赖的代理端口。

### 4.2 普通应用 UID 的实测

2026-11-29 在 GPU650 候选中安装普通 APK `lab.arm13.probe`：

- PackageManager 分配 `userId=10077`，运行进程也实际以 UID 10077 运行。
- `android.permission.INTERNET` 已授予；PackageManager 记录该包的 `gids=[3003]`（`inet` supplementary group）。
- 应用自身完成 DNS 解析，并通过默认 TLS 校验完成 HTTPS，返回 HTTP 200，cipher 为 `TLS_AES_128_GCM_SHA256`。
- Android netd 正常运行；该次采样未观察到 UID firewall deny 规则，也没有对应 UID 被放入 bandwidth denied list。
- 该候选没有启用 UID broker preload；普通应用原生 UID 联网已通过。

因此，当前 PDEM30 证据**没有复现“应用 UID 创建失败”或“普通应用不能联网”**。不能因为项目其他设备曾遇到 UID/BPF 冲突，就默认给 PDEM30 强制安装 broker。

测试中出现 `BpfHandler: Failed to get current configuration: Bad file descriptor` 和 `resolv: Failed to tag socket: Bad file descriptor`。但同一应用仍完成 DNS 和 HTTPS 200。应把它记录为 BPF/socket tagging 诊断告警；没有证据证明它是 UID 分配失败或实际联网阻断。当前也没有 PDEM30 宿主 BPF attach/map 的完整审计结果。

### 4.3 不要混淆的三套 UID/权限控制

1. **Android 应用联网权限**：PackageManager 安装包并分配 UID；`INTERNET` 权限及 Android 网络策略决定应用是否可联网。Android 通常通过 `inet` supplementary group（GID 3003）体现 INTERNET 权限，但具体进程组应现场核实。
2. **UID Network Manager / broker allowlist**：仅在目标宿主确实存在 UID socket/BPF 冲突时，按包名解析 UID，将选中应用的 socket 交给 UID 2000 broker 创建，再用 `SCM_RIGHTS` 传回 fd。它不负责分配 Android app UID，也不授予 root。broker 会改变 socket 的宿主计量/所有权身份；不能宣传为原生 UID 隔离修复。
3. **Magisk Superuser 授权**：单独的 root 授权数据库/策略。允许应用联网不等于允许 `su`，在 Magisk 中允许 `su` 也不等于它已获得 INTERNET 权限或 broker allowlist。

若以后出现“shell UID 2000 能联网、普通应用不能联网”，分别检查 PackageManager UID/权限/进程 supplementary groups、netd UID firewall 状态、容器路由/DNS，以及宿主 BPF/socket_create/connect 证据。不要只测 ping，也不要仅凭 NAT 配置断言应用联网已修复。

## 5. Bootless Magisk、Zygisk Next 与 LSPosed

### 5.1 当前候选实测状态

GPU650 候选冷启动后的 2026-11-29 验收结果：

| 组件 | 版本 / 状态 |
|---|---|
| Magisk | Bootless Magisk 31.1；daemon 运行 |
| Magisk init service | `init.svc.redroid.magisk=running` |
| 模块阶段 | `sys.arm13.magisk.modules_ready=1` |
| 终端修复阶段 | `sys.arm13.magisk.terminal_ready=1` |
| Zygisk Next | 1.5.3（`880-22a1bf5-release`），64-bit Zygote 注入成功 |
| LSPosed | 2.2.1（7912），Framework API 102 |
| LSPosed 状态 | daemon running、`systemServerRequested=true`、`safeMode=false` |

LSPosed 的 system_server 映射中观察到 `zygisk_lsposed` 和 `zygisksu` 库；管理器显示 Activated。`installedModules=0`，没有第三方 Xposed 业务模块，因此只验收了框架接入，不代表任意业务 hook 已通过。

本候选使用外部 Zygisk Next，Magisk 内置 Zygisk 关闭。Bootless/custom-init 环境下管理器可能提示 Requires additional setup / reflash Magisk；不要执行需要修改宿主 boot image 的重装操作。

### 5.2 Magisk 模块生命周期与启动顺序

仓库 `config/init/redroid-magisk.rc` 的阶段关系是：

1. `post-fs-data` 启动 `redroid.magisk`，并同步等待 `redroid.magisk.wait`。
2. `arm13-magisk-start` 准备容器内挂载传播边界和 `/sbin` tmpfs，复制 Bootless Magisk 工具到 `/data/adb/magisk`，启动受保护的 `magiskd`，再执行 `magisk --post-fs-data`。
3. 模块挂载 helper 将受控的 Android 分区新挂载导出到容器 init 视图；PTY 修复成功后设置 `sys.arm13.magisk.terminal_ready=1`，模块阶段完成后设置 `sys.arm13.magisk.modules_ready=1`。
4. `late_start` 阶段执行 `magisk --service`；`sys.boot_completed=1` 后执行 `magisk --boot-complete`。

若模块准备失败，状态必须是 `modules_ready=failed`，不能仅因 daemon 存在就报告模块环境完整。该实现不修补宿主 boot image，也不向宿主加载 SELinux policy。

PDEM30 候选为配合 Next 1.5.3 使用直接启动 `app_process64` 的 Next 专用 Zygote rc；Magisk 内置 Zygisk 关闭，外部 Next 单独注入。该候选的普通应用网络探针未启用 UID broker preload，不能把其他分支的 FD wrapper/preload 方案叠加进来。

### 5.3 Superuser 显示授权但 `su` 无效：已定位的真实原因

第一次普通应用 root 测试时，`/system/xbin` 为 `0750 root:shell`。虽然 `/system/xbin/su` 指向 Magisk 且目标二进制可执行，但普通应用 UID 无法遍历父目录，`execve("/system/xbin/su")` 在到达 Magisk policy 检查前就返回 `EACCES`。

PDEM30 的已验证启动脚本修复是在 `magisk --post-fs-data` 成功后恢复标准目录权限：

```sh
chown 0:2000 /system/xbin
chmod 0755 /system/xbin
```

随后冷启动验证：

- `/system/xbin` 为 `0755 root:shell`。
- 已授权 MT Manager（包 `bin.mt.plus`，本次 UID 10084）执行 `su -c id` 返回 `uid=0(root)`。
- 未授权探针 UID 10077 和 ADB shell UID 2000 得到 `Permission denied`，这是预期的最小授权行为。
- 唯一持久 Superuser allow 项为 MT Manager UID 10084；不要把 shell UID 2000 或所有应用广泛授权。

**源码差异提醒：** 当前仓库 `config/bin/arm13-magisk-start` 版本尚不包含上述 `/system/xbin` 权限修复；该两行来自 PDEM30 实际部署研究脚本。本文记录的是已验证运行差异，不应误读成仓库通用脚本已经包含修复。若将其合入通用脚本，应先对目标镜像中 `/system/xbin` 的存在性、所有者和权限做条件化处理并单独回归。

### 5.4 custom init 的实际作用

GPU650 候选的 `custom_init=/init.arm13-caps`。仓库 `src/root/cap-init.c` 显示它是容器 PID 1 的受控 wrapper，而不是另一个完整 Android init：

1. 校验 `/data/adb/arm13-boot.conf` 中有限的显示参数，并拒绝不安全文件属性或未知参数。
2. 运行时要求 PID 为 1、UID/EUID 为 0，且原始 `/init.droidspaces` 是 root-owned 且不可被组/其他用户写入的普通文件。
3. 从 capability bounding set 删除 `CAP_SYS_MODULE`、`CAP_SYS_RAWIO`、`CAP_SYS_PACCT`、`CAP_MAC_OVERRIDE`、`CAP_AUDIT_READ`。
4. 将根挂载递归设为 private，避免容器挂载传播到宿主。
5. 最终 `execv("/init", ...)`，传入 ReDroid 固定参数、显示参数及 `androidboot.selinux=permissive`。

它不创建 user namespace、不做 UID/GID remap、不操作宿主 sysctl/BPF/firewall，也不加载宿主 SELinux policy。`allow_sandboxing=1` 不能替代 UID mapping。当前容器 PID 1 仍是 UID 0，`CapEff/CapBnd` 仍保留较大能力集合，`Seccomp=2`；因此不能把该配置宣传成完整的非特权容器隔离。

宿主 SELinux 仍为 Enforcing，候选 `selinux_permissive=0`。容器内进程可见的安全域与宿主原生 Android init/zygote 域不同；不能通过 UI 开关或伪造 `getenforce` 输出声称已切换成原生 `u:r:init:s0` / `u:r:zygote:s0`。

### 5.5 LSPosed 的保留限制

LSPosed 安装器中的 `sign_tool` 曾输出 Skipped 并以成功状态退出，但没有生成 `/data/adb/lspd/license.pb`。框架仍报告 Activated、`lspctl` daemon 正常；应记录为观测到的激活状态，不推导为 license 文件存在，也没有通过伪造 license 或绕过校验处理。模块仓库浏览失败不影响本次框架状态；没有第三方模块的业务 hook 验收。

## 6. Qualcomm Codec2：冷启动四路径验收

2026-11-29 对独立 `redroid13pdem30-gpu650` 候选完整 stop/start 后，QTI Codec2 四条路径均通过：

| Codec2 组件 | 冷启动结果 |
|---|---|
| `c2.qti.avc.encoder` | PASS，30 帧 H.264 |
| `c2.qti.hevc.encoder` | PASS，30 帧 HEVC |
| `c2.qti.avc.decoder` | PASS，30 帧 + EOS |
| `c2.qti.hevc.decoder` | PASS，30 帧 + EOS |

输入测试为 320×240、15 fps、600 kbps。H.264/HEVC 编码输出经 ffprobe 检查，再由 FFmpeg 独立解码；独立解码 NV12 与 QTI 硬件解码 NV12 字节完全一致（0 differing bytes，MAE 0）。这是四个指定路径的实测，不代表所有分辨率、profile、色彩格式或实时负载均通过。

### 6.1 关键启动问题及修复

- 候选 BinderFS 的 `vndbinder` context manager 固定 manager UID 为 0，而原 `vndservicemanager` 以 UID 1000 运行，导致 `BINDER_SET_CONTEXT_MGR bad uid 1000 != 0`。将该候选 manager 服务改为 UID/GID 0 后才可注册 context。
- 随后发现老 vendor manager 期望 vendor Parcel `VNDR`，Codec2 进程却加载 system Binder `SYST`。Codec2 launcher 将 `/apex/com.android.vndk.v33/lib64` 提到 `LD_LIBRARY_PATH` 最前，确保 Codec2 使用 Android 13 VNDK33 vendor Binder/HIDL 库；旧 manager 保留独立 VNDK30 兼容库集合。
- `vndservicemanager` 使用独立的 VNDK30 compatibility closure；Codec2 launcher 使用 VNDK33。不要把两套 ABI 库路径混为一谈。
- `/dev/video32`、`/dev/video33` 持久设为 `root:1006 0660`；`/dev/ion` 保持观察到的 `root:786 0666`，没有通过改 ION 权限解决问题。
- 未通过关闭 CFI 解决问题。容器内 manager 观察到 `u:r:droidspacesd:s0`，不是原生 `vndservicemanager` 域；初次 root manager 注册出现 `permissive=1` service-manager denial，这是容器策略限制的记录，不代表宿主 SELinux 已关闭。

Codec2 service 在 boot complete 后启动，运行 UID 为 `mediacodec`，group 包含 camera/drmrpc/mediadrm。完整启动验收观察到 HIDL `IComponentStore/default` 注册，`vndservicemanager` 和 `pdem30-qti-codec2` 均 running。

## 7. scrcpy：stock 5.0.1 + Qualcomm H.264

### 7.1 已验证组合

- scrcpy client/server：stock 5.0.1；强制使用安装的 stock server。
- Android 编码器：`c2.qti.avc.encoder`（Qualcomm hardware encoder）。
- scrcpy encoder option：`vendor.qti-ext-enc-linear-color-format.value:int=1`。
- PC 解码：GUI 实测 VA-API；正常流为 720×1280 H.264。
- GUI：鼠标点击 Android Home 导航返回 Launcher；键盘输入 `Settings` 出现在 Launcher 搜索框。
- ADB：只对候选转发端口做 reconnect；脚本等待 `sys.boot_completed=1` 并校验 Android 13 / API 33 / `redroid_arm64_only`，不把宿主 ADB 5555 当作容器。

### 7.2 C2D 依赖

scrcpy 画面链路需要 QTI C2D 依赖。实际从 PDEM30 宿主 `/vendor/lib64/libc2d30_bltlib.so` 原样复制到候选 Codec2 stage；没有修改宿主 `/vendor`。活动的 `media.hwcodec` 进程映射中观察到 stage 内的 `libc2d30_bltlib.so`、`libC2D2.so`、`libgsl.so`、`libadreno_utils.so`，`libion.so` 则来自 VNDK33 APEX。候选冷启动后这些依赖仍然存在，stock scrcpy 可以继续编码和录制。

当前 vendor Codec2 binary 的 SHA256 不匹配项目中 `patch-qti-linear-default.py` 所要求的输入哈希；该脚本拒绝未知输入是正确行为。本次没有按偏移修改 vendor binary，而是通过 scrcpy 显式传递 linear color-format option。日志中仍有 `StandardCaps` / `OPAQUE` 格式告警，但本次流成功输出；不能据此声称所有 Surface/GraphicBuffer 格式均受支持。

### 7.3 启动脚本

仓库提供 `scripts/redroid-pdem30-scrcpy.sh`。在工作站上将 `INNER_ADB` 设为 PDEM30 的 ReDroid 转发地址（端口 15622），例如：

```bash
INNER_ADB='<PDEM30-LAN-IP>:15622' scripts/redroid-pdem30-scrcpy.sh
```

默认选择 VA-API；设置 `SCRCPY_HWDEC=` 可让 scrcpy 自动选择解码器。脚本会验证目标 guest 身份、使用 stock server、选择 QTI AVC encoder 并设置 linear color-format option。不要将 `INNER_ADB` 指向宿主 ADB 端口 5555。

尚未验收音频转发、旋转/分辨率切换、一小时耐久、所有 Surface/GraphicBuffer 格式或所有视频 profile。当前结论是工作中的 H.264 视频 + 基础鼠标/键盘控制路径。

## 8. 已知未完成项与复测清单

- PDEM30 宿主 BPF 程序/map attach 关系尚未做完整只读审计；当前普通应用 HTTPS 通过，但不能据此推断宿主所有 UID/socket BPF 规则均无影响。
- `BpfHandler` socket-tagging `Bad file descriptor` 告警仍需解释；当前只证明它没有阻止测试 APK 完成 DNS/HTTPS。
- #11 BinderFS 已启动和挂载，但仍应继续做多轮容器冷启动/停止及独立 Binder context 创建/销毁回归。
- Magisk `/system/xbin` 权限修复存在于 PDEM30 研究部署脚本，尚未合并到仓库通用 `config/bin/arm13-magisk-start`；需要单独评估是否条件化合入。
- Magisk 只验证单一 app root allow 项；不要扩大 root 授权。LSPosed 没有第三方业务模块 hook 验收。
- Codec2 当前验证四个 H.264/HEVC encode/decode 路径；不代表全部分辨率/格式/profile。
- scrcpy 未验证音频、长时间耐久和全部显示格式。
- 2026-11-26 namespace/NAT/OverlayFS 结果属于较早回归，不是 #11 当前镜像的全量重跑。

## 9. 2026-11-30 清理、启动与当前实机验收

### 9.1 容器清理范围

操作前 Droidspaces v7.2.0 报告 5 个实例、全部停止，且没有活动的 Droidspaces rootfs mount。只删除了两个已确认独立的实验实例及其专属数据：

- `redroid13pdem30-dio-a` 配置，以及其独立 `/data/local/Droidspaces/loop-dio-ab/` 实验目录（DIO on/off 两份镜像、配置和 helper 资产）。
- `redroid13pdem30-gpu` 配置及独立 `rootfs-gpu-turnip.img`。

明确保留：

- `redroid13pdem30-gpu650`、`rootfs.img`、`rootfs.img.pre-magisk-20261129`、配置和校验清单。
- 稳定基线 `redroid13pdem30` 及 `rootfs-working.img`。
- `Ubuntu24` 及其 `rootfs.img`。

清理后 Droidspaces 只报告 3 个实例：上述稳定基线、Ubuntu24 和 GPU650。没有删除其它设备的 ADB 连接、Docker 镜像或用户数据。

### 9.2 GPU650 启动结果

复用现有 6 GiB `rootfs.img` 和原 `container.config`，没有重建 rootfs、清空 `/data` 或重编译 Android。通过 Droidspaces v7.2.0 启动：

```sh
su -c '/data/local/Droidspaces/bin/droidspaces --name=redroid13pdem30-gpu650 -C /data/local/Droidspaces/Containers/redroid13pdem30-gpu650/container.config start'
```

本轮宿主容器 PID 为 19602；NAT `172.28.3.12/16`，网关 `172.28.0.1`，上行 `wlan0`，宿主 TCP 15622 转发到 guest TCP 5555。Droidspaces 报告 GPU-only、9 个 bind mount、`/init.arm13-caps`、`privileged=nocaps`、sandboxing enabled、2.5 GiB memory limit。Guest ADB 使用 PDEM30 当前局域网地址的 TCP 15622 转发端口；仓库不固定记录手机的私网地址。

启动后 Android 13 / API 33 / arm64，`sys.boot_completed=1`。guest `/dev/binder`、`/dev/hwbinder`、`/dev/vndbinder` 分别为 major 486、minor 4/5/6；`service list` 有 224 项，activity、package、audio、SurfaceFlinger 服务均可查询。

### 9.3 本轮实测结果

| 项目 | 当前实测 | 结果 |
|---|---|---|
| 普通 UID 网络 | `lab.arm13.probe` UID 10077，INTERNET 已授予且 GID 3003；private storage、SharedMemory、DNS、默认 TLS HTTPS 200 | PASS |
| Android 网络 | eth0 `172.28.3.12/16`，DNS `1.1.1.1` / `8.8.8.8`，ConnectivityService `VALIDATED` | PASS |
| GPU renderer | ANGLE 2.1.1，Vulkan 1.3.363，Turnip Adreno 650 | PASS |
| GLES 绘制 | `GPU_DRAW=PASS`，120 帧，720×1136，像素抽样 `64,64;191,191` | PASS |
| AHardwareBuffer | `AHB_IMPORT_RELEASE=PASS`，128 次 import/release；Java close 128 次 | PASS |
| QTI AVC/HEVC 编码 | `c2.qti.avc.encoder`、`c2.qti.hevc.encoder`，各 30 帧 | PASS |
| QTI AVC/HEVC 解码 | `c2.qti.avc.decoder`、`c2.qti.hevc.decoder`，各 30 帧 + EOS | PASS |
| Codec2 service | `vndservicemanager`、`pdem30-qti-codec2` running；HIDL `IComponentStore/default` 已注册 | PASS |
| Magisk | 31.1；daemon running，`modules_ready=1`、`terminal_ready=1` | PASS |
| Zygisk Next | 1.5.3 build 880；zygote/inject state active，加载 `zygisk_lsposed`，无 module issue | PASS |
| LSPosed | `lspd` 进程运行；本轮 `lspctl` CLI 无法在 Droidspaces run 的非 Android-runtime shell 环境读取状态 | 部分验证 |
| scrcpy | stock 5.0.1，QTI AVC encoder，VA-API 解码，720×1280 H.264；22 帧、4.77 s，FFmpeg 全流解码通过 | PASS |

普通 UID 网络探针本轮日志再次出现 `BpfHandler` / `resolv` socket-tagging `Bad file descriptor`，但同一 UID 10077 仍完成 DNS 和 HTTPS 200。GPU 绘制期间仍出现 KGSL `invalid ioctl code 0xC0200956` 诊断，另有一次 AHB Binder ioctl `-22`；AHB import/release 和实际绘制均通过。它们应保留为非致命诊断，不宣称所有 KGSL ioctl、AHB usage 或图形格式均已支持。

scrcpy 输出文件保存在研究证据包 `runtime-acceptance-20261130/scrcpy-gpu650-h264-vaapi.mp4`，格式 H.264、720×1280、yuv420p；22 帧全流由 FFmpeg 解码通过。`--no-window` 与显式 VA-API 解码不兼容，因此本轮使用正常 GUI 播放窗口录制，不使用 `--no-window`。

### 9.4 本轮验收边界

- 未重启手机；service.d 的真实开机自动执行尚未通过下一次宿主 reboot 证实。
- 未验证一小时耐久、scrcpy 音频、旋转/分辨率切换及所有 Surface/GraphicBuffer 格式。
- `lspctl` 在当前 Droidspaces run shell 中报告 Android runtime environment unavailable；本轮仅确认 Next 注入状态和 `lspd` 进程。LSPosed 上次完整 JSON 状态见 2026-11-29 研究报告，本轮没有重新声称完整 status pass。
- `dumpsys media.codec` 在该 guest 不存在；本轮以 HIDL `IComponentStore/default` 注册和实际四路径 30 帧编码/解码为 Codec2 验收依据。
- 没有执行内核、AOSP、Mesa 或 vendor Codec2 编译；复用了已存在的候选镜像、静态 BinderFS helper 和 guest 测试 APK。

## 10. 本次研究证据位置

以下是执行本次记录的工作站研究目录，不属于本 Git 仓库已跟踪文件；将来若要独立复验，应保留原始实验包并核对哈希：

```text
/home/debian/ai/chat-on-steroids/research/droidspaces/artifacts-redroid13pdem30-stage-20261129/
  README.md
  final-validation.md
  candidate-network-validation.md
  binderfs_create_pdem30.c
  binderfs_create_pdem30
  codec-host-abi/README.md
  codec-host-abi/probe/cold-start-codec-log.txt
  codec-host-abi/probe/cold-start-runtime-state.txt
  scrcpy/README.md
  scrcpy/pdem30-redroid13-scrcpy.sh
  scrcpy/scrcpy-post-cold-start.mp4
  runtime-acceptance-20261130/scrcpy-gpu650-h264-vaapi.mp4

/home/debian/ai/chat-on-steroids/research/droidspaces/pdem30-flash-20261129/VERIFICATION.txt
/home/debian/ai/chat-on-steroids/research/droidspaces/artifacts-kernel9-ci-20261127-run46006112418/RUNTIME-RESULTS.md
```

最后一项是历史 #9 运行回归，不是当前 #11 的构建步骤或验收报告。
