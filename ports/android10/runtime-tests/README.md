# 独立运行时测试

这些测试不会自动连接 adb、启动容器或替换 daemon。此前手机上的 ARM32 验证发生在收到保留该设备给其他窗口的要求之前。其后仅按用户许可读取模块和日志，没有继续执行设备测试。

## 主机检查

先将 Droidspaces-OSS 固定到 runtime-validation.json 中的 commit，并应用同目录的运行时补丁。把源码目录作为参数传给：

```sh
CAPTEST_CC=/path/to/x86_64-linux-musl-gcc ./run-host-tests.sh /path/to/Droidspaces-OSS
```

能力测试截获 capget/capset/prctl，只检查规则及失败处理，不修改运行测试的进程或主机能力集。BPF 测试解释执行已有的 policy.dump，覆盖 64/32 位、未知架构、0-511 号调用和多个参数组合。

## BPF 转储与设备侧测试来源

dump-policy.c 需用 AArch64 编译器和 `-I源码/src/include -I源码/src -Dprctl=capture_prctl` 编译；它截获过滤器安装，只打印实际生成的 BPF，不调用 reboot/模块加载/kexec/时钟修改。当前 policy.dump 来自该程序的实际 ARM64 输出。

live-filter.c 安装仅属于自身进程及后代的过滤器，再 exec 指定的 ARM32 ELF。arm32.S 只调用 getpid、socket(AF_ALG)、write 和 exit；AF_ALG 必须被过滤器以 EPERM 拒绝。结果保存在 live-results.txt。这不是完整 Android 启动或 LKM 稳定性验证。

重新执行设备测试必须由当前设备的负责人协调，先核对型号、内核和序列号，并明确使用 adb -s；本脚本不做这些操作。
