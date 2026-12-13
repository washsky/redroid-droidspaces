# mondrian 宿主重启排查与 nsproxy 修复

2026-12-13 更新。设备为 23013RK75C，内核 5.10.236-android12-9-00003-gfb24cf99ad97-ab14313284。Droidspaces LKM v0.1.27，lkm4ctr 4.0.5，inline_hooks=N。适用对象是运行容器的宿主内核模块。Android 10 镜像不含此修复。

## 现象与归因

运行多个 Android 容器、游戏和脚本期间，宿主多次记录 `BUG: scheduling while atomic: Thread-2/.../0x00000002`，部分异常随后出现 `Oops: Fatal exception` 或 `Aiee, killing interrupt handler!` 并整机重启。多次非致命告警通过线程创建、退出和容器归属对应到 arm 容器的 lspd。LSPosed 是观察到的触发者之一，不能据此归责宿主 LSPosed 或 Zygisk Next，禁用一个触发者也不能修复共享内核。

典型调用链为 `vendor_kernel_hook_setns → vns_sys_setns → vns_registry_set_nsproxy → vns_free_nsproxy → put_mnt_ns → namespace_unlock → synchronize_rcu_expedited`。最后一次引用释放可能等待 RCU。[原件反汇编记录](../ports/android10/device-module-review.json)显示释放调用位于 +0x118，返回偏移 +0x11c，解锁在 +0x138，符合异常栈。栈中单独出现 kretprobe_trampoline 无法界定整个函数的上下文。更早的 free_nsproxy CFI 故障是否同源仍不确定。

## 修复与复核

基于 [lkm4ctr d033555](https://github.com/cyanmint/lkm4ctr/tree/d033555d2d7f9c302b45d787ebcbbe9faed434fc) 加 [Droidspaces LKM 89cbefc](https://github.com/misaka5202/droidspaces-lkm/tree/89cbefcc214e6386fa6ea6fc67dadb22e2b1a064) 的 11 个补丁。[本次增量](patches/mondrian-nsproxy.patch)仅改 glue/vendor_kernel_module.c。锁内先取得新引用，保存旧指针并发布新指针。解锁并恢复中断后再释放旧引用。新旧相同时先取引用也能保证对象存活。

1. 修改前备份源码、原模块和安装目录。离线检查新旧相同、空指针、并发交换与最后一次释放时的锁状态。按目标 KMI android12-5.10 构建。不要跨内核复制模块。
2. 重建旧版的代码节与设备原件逐字节一致。1078 个函数符号中仅目标函数指令变化。修补版 +0x100 解锁，+0x128 最终释放。两份模块的 __versions 为空，未做逐符号 CRC 核对。
3. 正常重启后核对实际加载的 ELF Build ID 与 srcversion。版本标签没有变化。原件 Build ID 为 `8f90268e07b902aee15e39292a956c7ff28a161f`，修补版为 `98563f442b1d1dd4b9eaff759bb95a0b6dc812eb`，修补版 srcversion 为 `A4A8916F347B452AA4DF1B6`。保留原参数和宿主 SELinux Enforcing。
4. 12 月 13 日约 13:30 北京时间复查，当前启动原因 reboot,shell，uptime 超过 10 小时 26 分钟，boot ID 与凌晨 04:12 的观察记录一致。加载的 srcversion 匹配修补版，inline_hooks=N。可见 dmesg 中未匹配到 scheduling while atomic、CFI failure、Oops 或 kernel panic。期间有计划内重启，以上仅统计最近一次开机至复查的时间。结果支持修复有效，环形日志覆盖有限，不能保证所有重启都已解决。

再次出现异常时先保存 pstore、启动原因及内核日志，再恢复容器。结合时间、PID/TGID、线程生命周期、cgroup 与命名空间核对归属，避免 PID 复用。避免刻意重放可能引起 panic 的操作。若加载或稳定性异常，使用本机留存的原件和匹配的恢复环境回退，重启后重新核对加载身份。
