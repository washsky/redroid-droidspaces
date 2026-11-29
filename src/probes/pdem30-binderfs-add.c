/* SPDX-License-Identifier: GPL-2.0 WITH Linux-syscall-note */
/*
 * PDEM30 / SM8250 BinderFS helper.
 *
 * The running 4.19.157-perf kernel exports binderfs_device.major/minor as
 * __u8. Keep this target-specific UAPI layout: do not substitute a host
 * binderfs header with wider fields, because that changes the ioctl size.
 */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/stat.h>

#define BINDERFS_MAX_NAME 255
struct binderfs_device {
    char name[BINDERFS_MAX_NAME + 1];
    uint8_t major;
    uint8_t minor;
};

#define BINDER_CTL_ADD _IOWR('b', 1, struct binderfs_device)

int main(int argc, char **argv) {
    int fd;
    int i;

    if (argc < 2) {
        fprintf(stderr, "usage: %s name [name ...]\n", argv[0]);
        return 2;
    }

    fd = open("/dev/binderfs/binder-control", O_RDONLY | O_CLOEXEC);
    if (fd < 0) {
        perror("open /dev/binderfs/binder-control");
        return 1;
    }

    for (i = 1; i < argc; ++i) {
        struct binderfs_device dev;
        char path[300];

        if (strlen(argv[i]) == 0 || strlen(argv[i]) > BINDERFS_MAX_NAME ||
            strchr(argv[i], '/') != NULL) {
            fprintf(stderr, "invalid BinderFS name: %s\n", argv[i]);
            close(fd);
            return 2;
        }

        memset(&dev, 0, sizeof(dev));
        strcpy(dev.name, argv[i]);
        if (ioctl(fd, BINDER_CTL_ADD, &dev) < 0) {
            fprintf(stderr, "BINDER_CTL_ADD %s: errno=%d (%s)\n",
                    argv[i], errno, strerror(errno));
            close(fd);
            return 1;
        }

        snprintf(path, sizeof(path), "/dev/binderfs/%s", dev.name);
        if (chmod(path, 0666) < 0) {
            perror("chmod BinderFS node");
            close(fd);
            return 1;
        }

        /* major is 8-bit in this kernel UAPI; BinderFS creates the node. */
        printf("created %s (kernel major/minor fields %u:%u), mode=0666\n",
               path, dev.major, dev.minor);
    }

    close(fd);
    return 0;
}
