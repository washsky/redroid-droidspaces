#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static bool enabled;

__attribute__((constructor)) static void initialize(void) {
    char executable[128];
    const char *setting = getenv("ARM13_DNS_UID_COMPAT");
    ssize_t length = readlink("/proc/self/exe", executable, sizeof(executable) - 1);
    if (!setting || strcmp(setting, "1") || length < 0) return;
    executable[length] = '\0';
    enabled = getuid() == 0 && !strcmp(executable, "/system/bin/netd");
}

static bool selected_uid(uid_t uid) {
    if (uid < 10000) return false;
    int fd = open("/dev/arm13-netbroker/uids", O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return false;
    struct stat status;
    if (fstat(fd, &status) || !S_ISREG(status.st_mode) || status.st_uid != 2000 ||
        (status.st_mode & 0022) || status.st_size > 32768) {
        close(fd);
        return false;
    }
    FILE *file = fdopen(fd, "r");
    if (!file) {
        close(fd);
        return false;
    }
    char line[64];
    bool found = false;
    while (fgets(line, sizeof(line), file)) {
        char *end;
        errno = 0;
        unsigned long value = strtoul(line, &end, 10);
        if (!errno && end != line && (*end == '\n' || *end == '\0') && value == uid) {
            found = true;
            break;
        }
    }
    if (ferror(file)) found = false;
    fclose(file);
    return found;
}

static bool resolver_socket(int fd, void *caller) {
    Dl_info info;
    if (!dladdr(caller, &info) || !info.dli_fname) return false;
    const char *name = strrchr(info.dli_fname, '/');
    if (strncmp(info.dli_fname, "/apex/com.android.resolv", 24) ||
        !name || strcmp(name, "/libnetd_resolv.so")) return false;
    int domain;
    int type;
    socklen_t length = sizeof(domain);
    if (getsockopt(fd, SOL_SOCKET, SO_DOMAIN, &domain, &length)) return false;
    length = sizeof(type);
    if (getsockopt(fd, SOL_SOCKET, SO_TYPE, &type, &length)) return false;
    return (domain == AF_INET || domain == AF_INET6) &&
           (type == SOCK_DGRAM || type == SOCK_STREAM);
}

__attribute__((visibility("default")))
int fchown(int fd, uid_t owner, gid_t group) {
    int saved_errno = errno;
    if (enabled && group == (gid_t)-1 && selected_uid(owner) &&
        resolver_socket(fd, __builtin_return_address(0))) owner = 2000;
    errno = saved_errno;
    return (int)syscall(SYS_fchown, fd, owner, group);
}
