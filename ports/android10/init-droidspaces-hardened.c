#include <errno.h>
#include <fcntl.h>
#include <linux/audit.h>
#include <linux/capability.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static int reboot_guard(void) {
    struct sock_filter filter[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, arch)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, AUDIT_ARCH_AARCH64, 0, 4),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_reboot, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EPERM),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, AUDIT_ARCH_ARM, 0, 4),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 88, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EPERM),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
    };
    struct sock_fprog program = {sizeof(filter) / sizeof(filter[0]), filter};
    return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program);
}
int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--probe-guard")) {
        if (reboot_guard()) return 126;
        // Invalid magic cannot request a real reboot, even if the filter is broken.
        errno = 0;
        long result = syscall(__NR_reboot, 0, 0, 0, 0);
        printf("INVALID_MAGIC result=%ld errno=%d expected=%d\n", result, errno, EPERM);
        return result == -1 && errno == EPERM ? 0 : 127;
    }
    struct stat marker;
    if (getpid() != 1 || getuid() || stat("/system/etc/droidspaces-container", &marker) ||
        !S_ISREG(marker.st_mode) || marker.st_uid || (marker.st_mode & 022)) return 125;
    struct rlimit limit;
    unsigned long top = 65536;
    if (!getrlimit(RLIMIT_NOFILE, &limit) && limit.rlim_cur < top) top = limit.rlim_cur;
    for (unsigned long fd = 3; fd < top; ++fd) close((int)fd);
    if (mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL)) return 126;
    if (reboot_guard()) return 126;
    // Keep the five drops already used by the Android 13 wrapper even when
    // the runtime is started with nocaps for a compatibility comparison.
    const int drops[] = {CAP_SYS_MODULE, CAP_SYS_RAWIO, CAP_SYS_PACCT,
        CAP_MAC_OVERRIDE, CAP_AUDIT_READ, CAP_SYS_BOOT, CAP_SYS_TIME,
        CAP_AUDIT_CONTROL, CAP_SYSLOG};
    for (unsigned int i = 0; i < sizeof(drops) / sizeof(drops[0]); ++i) {
        if (prctl(PR_CAPBSET_DROP, drops[i], 0, 0, 0)) return 126;
    }
    char *const args[] = {"/init", "qemu=1", "androidboot.hardware=redroid",
        "ro.logd.kernel=false", "ro.logd.auditd=false",
        "androidboot.redroid_net_mode=dhcp", "androidboot.redroid_gpu_mode=guest",
        "androidboot.redroid_width=720", "androidboot.redroid_height=1280",
        "androidboot.redroid_dpi=320", "androidboot.redroid_fps=30", NULL};
    execv(args[0], args);
    perror("exec /init");
    return 127;
}
