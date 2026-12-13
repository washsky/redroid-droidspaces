# PDEM30 关闭 Allow Sandboxing 验收

2026-12-12，PDEM30，内核 4.19.157-perf+，宿主 SELinux Enforcing。镜像见 standard-v2.sha256，解压后在手机校验通过。独立运行时 SHA256 为 77932eb15c4fe89a4770e6de3b447b7c2371a503e5fa310f98c41133143c6001。对照 r10std1212，新建 r10off，除实例标识、根目录、独立 Binder 节点、网络地址和端口外，仅把 allow_sandboxing 从 1 改为 0。两侧均无 privileged 标签，内存配置 2 GiB。

| 观察项 | 开启 | 关闭 |
| --- | --- | --- |
| PID 1 CapBnd | 00000000bdacfffb | 00000000bda4fffb |
| PID 1 Seccomp | 2 | 2 |
| /run/droidspaces 下的挂载 | vproc、proc、sys | vproc |

关闭时少了 SYS_PTRACE。PID 1 仍有 24 项能力，包括 SYS_ADMIN。UID 映射 0 0 4294967295。两个模式均非 rootless。

首次启动和正常停启后均测得 sys.boot_completed=1，双 zygote、Wi-Fi HAL、system_server 正常，域名 ping 成功，检查时 crash 缓冲区空。首次启动设置应用成功。system_server CapEff 为 0x4807c20，Wi-Fi HAL 为 0x3000。

测试 APK 无网络权限，WebView 158.0.8127.92 两次加载本地 HTML 并执行 JavaScript，结果均为 ready42。应用 UID 10090，渲染进程 UID 99000，两者 CapEff 和 CapBnd 均为 0，Seccomp=2，渲染进程 NoNewPrivs=1。仅验证此应用和渲染流程。

Ubuntu20 aosp13-r82 的 frameworks/base HEAD 2391f0824ac30b5fba264f01fc6e4ae75db9c2f4，ZygoteInit.java 第 709 行仍有低位符号扩展。提取原式在 JDK 上执行，使用 0x1effecffff 时结果正确，使用上述两组 Android 10 掩码时均多出 0x1800000000。Android 13 未改动，不能据此归因历史 Next 故障。

未安装 Magisk、Zygisk Next 或 LSPosed，不能推断模块兼容性。未验证硬件图形、长期稳定性或其他设备。验收后卸载测试 APK，移除 15629 转发并停止 r10off，保留独立镜像与配置。原实例及项目默认值不变。
