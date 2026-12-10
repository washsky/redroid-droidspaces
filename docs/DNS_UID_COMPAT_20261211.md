# 系统 DNS 的应用 UID 兼容修复

2026-12-11，Asia/Shanghai。已部署到 SM8475 / API35 宿主上的 redroid13arm 和 redroid13repro，两者内层均为 Android 13 / ARM64。

## 故障证据

应用 com.awcocxb:sc 请求 lrcc.hexiny.com 时出现 UnknownHostException 和 EAI_NODATA，游戏资源请求出现 DNS Failed:7。同一容器内 shell UID2000 可以解析、访问这些域名。用 su.aosp 切换为应用 UID，加载现有 libarm13_socketbroker.so 后仍可复现解析失败。

临时跟踪容器 netd 得到以下调用序列，简化后的记录保留了错误发生的位置。

```text
socket(AF_INET, SOCK_DGRAM|SOCK_CLOEXEC, IPPROTO_IP) = 40
fchown(40, 10080, -1) = 0
setsockopt(40, SOL_SOCKET, SO_MARK, ...) = 0
connect(40, 1.1.1.1:53) = 0
sendto(40, <DNS query>, ...) = -1 EPERM
```

系统解析由 netd 的 resolver 执行，DNS socket 被改为原应用 UID 所有，宿主网络权限又按这个数值 UID 生效。内层 UID10080 在宿主对应 sharedstoragebackup，UID10083 对应 statementservice。该现象与既有共享内核 UID/BPF 问题一致。此次确认到 sendto 的 EPERM，尚未把拒绝精确归到某一个 BPF program ID。

现有 broker 在应用进程拦截 socket()，独立运行的 netd 不会使用应用的 preload。单独更换 DNS 服务器仍会经过这个所有权路径。

## 修复实现

[dns-uid-compat.c](../src/netmanager/dns-uid-compat.c) 编译为 libarm13_dns_uid_compat.so，只在容器 netd 的服务配置中显式加载。它拦截 fchown，并同时检查以下条件。

- ARM13_DNS_UID_COMPAT=1，进程 UID 为 root，真实可执行路径为 /system/bin/netd。
- 调用来自 resolver APEX 内的 libnetd_resolv.so。
- owner 是 /dev/arm13-netbroker/uids 内已选应用 UID，group 参数为 -1。
- fd 是 AF_INET/AF_INET6 的 UDP 或 TCP socket。

符合条件时，将本次 DNS socket owner 改为 UID2000，随后执行真实 fchown 系统调用并返回其结果。名单缺失、格式不匹配或检查失败时，使用原始参数执行系统调用。每次读取 broker 原子更新的运行名单，启停和包名选择继续由原管理器控制。

兼容库只调整 resolver socket 的所有者。应用 UID、DNS 请求者身份、netId、fwmark 及解析响应继续由原 resolver 处理。DNS 的宿主计量身份变为 UID2000，这是与既有 broker 相同的身份兼容取舍。当前 host ROM 下的 socket tagging 警告仍可能出现，成功与否应结合实际解析结果和发送调用判断。

## 构建与安装

新增产物已接入 [build-native.sh](../scripts/build-native.sh)。完整构建沿用仓库的 NDK_ROOT；本次只构建两个新增目标，使用 NDK r29 的 API33 ARM64 编译器。

```bash
mkdir -p out/native
cc="$NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android33-clang"
"$cc" -O2 -Wall -Wextra -Werror -shared -fPIC -fvisibility=hidden \
  src/netmanager/dns-uid-compat.c -ldl -o out/native/libarm13_dns_uid_compat.so
"$cc" -O2 -Wall -Wextra -Werror src/probes/network/dns-check.c \
  -o out/native/arm13-dns-check
```

本次产物 SHA256 为 aaba4a15eb5aee90b2adeb093e55248d04780d139491572d39a4acdca9d0c19b。两容器的 resolver 原件 SHA256 均为 52648bfc142f548c38c3155c4624462c3a886299f5ffde8883d518b601c53b78，记录它用于识别验收版本。源码或工具链改变后应重新记录产物哈希。

每个目标独立备份 /system/etc/init/netd.rc，再把新库安装到 /system/lib64/libarm13_dns_uid_compat.so，root:root、0644，并恢复 SELinux 文件标签。在现有 netd service 下合并两行环境设置。

```text
service netd /system/bin/netd
    setenv LD_PRELOAD /system/lib64/libarm13_dns_uid_compat.so
    setenv ARM13_DNS_UID_COMPAT 1
```

保留该 service 其余配置。如果已有 LD_PRELOAD，应先核对其库的用途并合并路径。新增库先落盘，再原子替换修改后的 rc；仅在两个文件都安装成功后冷启动该目标容器。本次原 rc 在各自容器内备份到 /data/adb/arm13-dns-uid-backup-20261211/netd.rc，两边各完成一次独立冷启动。

这组配置依赖当前可写容器镜像。其他 ROM/APEX 的加载命名空间和内部调用方式需要重新验证。查看 netd 的 maps 确认库确实加载，再检查下面的实际行为。

## 验证结果

[dns-check.c](../src/probes/network/dns-check.c) 通过 Android libc 的 getaddrinfo 查询系统 resolver。探针只做解析，不发起游戏业务。

```bash
adb -s "$INNER_ADB" push out/native/arm13-dns-check /data/local/tmp/arm13-dns-check
adb -s "$INNER_ADB" shell 'chmod 0755 /data/local/tmp/arm13-dns-check'
# 将下面的 10083 换成目标容器当前实际应用 UID。
adb -s "$INNER_ADB" shell 'su -c "/system/xbin/su.aosp 10083,10083,3003 /data/local/tmp/arm13-dns-check lrcc.hexiny.com www.baidu.com"'
```

| 检查 | 结果 |
|---|---|
| 修复前 arm 的 UID10083 | 两个测试域名均返回 EAI_NODATA |
| 先修 repro，同时保留未修 arm 作对照 | repro 成功，arm 仍失败 |
| arm 当前全部 10 个受管 UID | 每个 UID 查询四个测试域名均成功 |
| repro 当前全部 5 个受管 UID | 每个 UID 查询四个测试域名均成功 |
| repro 名单外 UID10150 的新查询 | 保留原 owner，sendto 仍返回 EPERM |
| shell UID2000 | 正常解析 |
| 两容器冷启动 | sys.boot_completed=1，netd 已加载兼容库，名单正常恢复 |

四个域名为 lrcc.hexiny.com、download.600396619-1-1.gcloudsvcs.com、www.baidu.com、github.com，共 60 个 UID/域名组合。百度返回了 A 和 AAAA 地址，探针不强制要求每个域名都有两个地址族。

修复后的 repro 跟踪确认，受管 UID 的 DNS socket 实际执行 fchown(fd, 2000, -1)，sendto 返回已发送字节数；名单外 UID10150 仍执行 fchown(fd, 10150, -1)。因此成功查询与 socket 身份调整有直接对应证据。

同一时段宿主及容器的 github.com 均返回 198.18.2.128，指定不同公网 DNS 也得到同样结果，符合上游 Fake-IP 代理的表现。Fake-IP 地址不能单独作为解析错误证据。上游还会给部分合成域名返回地址，所以这次名单外 UID 负向检查同时核对了实际 fchown 和 EPERM。

此次验收覆盖系统 DNS、名单范围及冷启动持久性。游戏登录、全部业务联网、DNS over TCP 回退和长时间稳定性尚未完整验收。TCP socket 分支已包含在兼容库中，当前直接跟踪验证的是 UDP53。

## 回退

在对应容器内，把该容器自己的备份 netd.rc 恢复到 /system/etc/init/netd.rc，保留 root:root、0644 和原文件标签，再仅冷启动这个容器。确认 netd 已恢复原始环境后，可移除兼容库文件。每个容器的备份独立使用。

本次部署没有调整联网应用名单。后续新应用先通过原管理器加入联网兼容名单，再用它实际的 UID 验证系统 DNS；直接绕过 libc 的自带解析器还需要验证应用自己的 socket 路径。
