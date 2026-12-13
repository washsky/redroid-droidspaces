# Android 10 ARM64 Droidspaces 加固候选

[下载标准 v2 镜像和独立运行时](https://github.com/washsky/redroid-droidspaces/releases/tag/android10-arm64-standard-v2) · [部署及验收边界](STANDARD-V2.md)

## 状态和判断边界

- v2 已在 PDEM30 的独立实例通过首次启动和再次启动，见 [真机验收记录](PDEM30.md) 和 [镜像校验值](standard-v2.sha256)。artifacts/standard-v2/build-record 下的 13 份补丁以 manifest-synced.xml 为基准，本目录的 Android 增量补丁以已准备好的基础版为基准，二者不能叠加。
- Droidspaces v7.3.0 的独立运行时已编译 ARM64、x86_64。ARM64 策略实际生成的 BPF 通过 65,536 个解释执行用例；手机上的独立测试进程继承过滤器后成功执行 ARM32 ELF，并验证 AF_ALG 被拒绝。 这些策略测试在辅助函数移入 seccomp.c 前进行，移入后重新交叉编译并通过主机测试。
- v2 使用独立 v7.3.0 加固运行时和 SwiftShader，省略 privileged 配置。PID 1 的权限数为 25。旧版 candidate.sha256 对应 v1，需要 nocaps 才通过本轮启动测试。
- Droidspaces 仍在初始 UID 命名空间运行。删除该开关不等于 rootless/userns 隔离。


## Android 10 移植内容

以 AOSP android-10.0.0_r47、官方 ReDroid 10 补丁和本项目 DHCP 修复为基础，逐项审查 redroid-pve；不直接运行它面向 11-15 分支的自动补丁脚本。

| 项目 | 本次处理 |
| --- | --- |
| init 的 mmap/kptr sysctl | 容器标记存在时跳过，避免改写宿主全局设置 |
| rlimit、nice、uevent socket/缓冲区 | 容器内按可恢复失败处理，常规分支保留原错误处理 |
| 服务 capabilities | 请求能力与实际 bounding set 取交集，保留检查和 capset 真正失败时的错误 |
| binderfs stats=global | Android 10 基线无需该选项，保留独立 binder 节点方案 |
| first-stage proc/sysfs/devpts | 保留运行时提供的挂载和掩码，避免 Android 重新覆盖 |
| lmkd | socket/epoll 边界修复；压力事件不可用时保留控制连接，明确监测限制 |
| AlarmManager | Handler 回退支持 listener，使用 elapsedRealtime 时间基准 |
| memfd | 建立后加 GROW/SHRINK 大小封印，并增加对应原生测试 |
| Android 13 专属 BPF 致命探测/BpfMap abort | Android 10 不存在同一故障路径，不伪造 BPF 加载成功 |
| PVE proc 卸载、start console、linkerconfig | 不照搬：Droidspaces 需要保留私有 proc/PTY，Android 10 无 linkerconfig 同构路径 |
| toybox CPU/内存展示 | 使用 Droidspaces 已提供的虚拟 proc 视图，不额外替换其挂载 |
| PVE 后续 modem/Wi-Fi 功能补丁 | 属于设备功能，不纳入本轮软件渲染和减权候选 |
| DHCP | 已从本项目历史记录移植，避免空指针、未初始化数据和并发读写 |
| init 重启路径 | 容器内 fatal/reboot 退出容器；包装器继承 AArch64/ARM reboot 拒绝规则 |
| 包装器能力 | 保留 Android 13 已用的 5 项删除，并额外删除 SYS_BOOT、SYS_TIME、AUDIT_CONTROL、SYSLOG；默认运行时已删除的项目不会恢复 |
| sysctl/logd | 不修改非网络宿主 sysctl；禁用 guest logd 内核和 audit 读取 |

`/system/etc/droidspaces-container` 为这份镜像的明确标记。包装器真实入口还要求 PID 1、UID 0、root 所有且不可被组/其他用户写的普通标记文件。探针只允许无效 magic 的 reboot 检查，不发送真实重启请求。

## 运行时补丁

基于 Droidspaces-OSS v7.3.0 commit `7bf4efabf8b8ce9a23feabbb323a79c28bb38672`。

- 按 audit arch 分派 AArch64 和 ARM32 系统调用号；未知架构仍拒绝，避免相同数字误匹配其他 ABI。
- 32 位执行不再需要关闭 seccomp；模块、kexec、AF_ALG、宿主时间修改和用户命名空间策略保留。
- 补上旧交叉编译头文件缺失的 clone3 规则，ARM32 time64 修改调用也拒绝。
- init、enter/run 都拒绝全部 reboot 调用；该候选的 guest reboot 请求将失败。使用运行时 stop 停止容器。
- 标准模式的 init 和 enter/run 都额外删除 SYS_BOOT、SYS_TIME、AUDIT_CONTROL、SYSLOG；包装器仍作为独立保护。
- 过滤器安装、能力读取、继承集清理或能力删除失败时终止进入流程。主机端验证覆盖 5 种能力配置和 3 种失败路径，没有改动主机能力集。
- 只供独立候选使用，不覆盖已安装的 v7.3.0 daemon。以后验证时必须用 `DS_NO_PROXY=1`，否则 CLI 会转给旧 daemon。

补丁：`droidspaces-v7.3.0-android10-hardening.patch`。
测试、实际 BPF 转储和结果：`runtime-tests/`、`runtime-validation.json`。
运行时及对应源码见发布附件，许可见 `runtime/LICENSE`。补丁已在干净的 v7.3.0 工作树上通过 `git apply --check`。

## 历史经验与稳定性

本项目的 [EXPERIMENT_LOG](../../docs/EXPERIMENT_LOG.md)、[ROOT_AND_SECURITY](../../docs/ROOT_AND_SECURITY.md) 和 [LSPosed 记录](../../docs/part2/MAGISK_ZYGISK_LSPOSED.md) 是本轮取舍的依据。保留已有容器和恢复路径；不靠全局关闭 SELinux、BPF、防火墙换取启动。此前的 Next 注入失败和重启不能只根据 capability 差值就认定根因。

宿主重启证据、模块修补及后续观察见 [mondrian 重启排查](../../docs/MONDRIAN_REBOOT.md)。本目录的 LKM JSON 仅记录修补前状态。

## 参考源码

- [washsky/redroid-droidspaces](https://github.com/washsky/redroid-droidspaces)
- [hqw700/redroid-pve](https://github.com/hqw700/redroid-pve/tree/234af6e42e95bea8d239cc6076f9a27ef40b5db9)
- [Droidspaces v7.3.0](https://github.com/ravindu644/Droidspaces-OSS/tree/7bf4efabf8b8ce9a23feabbb323a79c28bb38672)
- [lkm4ctr 被核对的源码](https://github.com/cyanmint/lkm4ctr/blob/d033555d2d7f9c302b45d787ebcbbe9faed434fc/glue/vendor_kernel_module.c)
