#include <arpa/inet.h>
#include <netdb.h>
#include <stdio.h>
#include <sys/socket.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s DOMAIN...\n", argv[0]);
        return 2;
    }
    int failed = 0;
    for (int i = 1; i < argc; i++) {
        struct addrinfo hints = {.ai_family = AF_UNSPEC, .ai_socktype = SOCK_STREAM};
        struct addrinfo *answers = NULL;
        int error = getaddrinfo(argv[i], NULL, &hints, &answers);
        if (error) {
            printf("uid=%u domain=%s error=%d %s\n", getuid(), argv[i], error, gai_strerror(error));
            failed = 1;
            continue;
        }
        for (struct addrinfo *entry = answers; entry; entry = entry->ai_next) {
            char address[NI_MAXHOST];
            if (!getnameinfo(entry->ai_addr, entry->ai_addrlen, address, sizeof(address),
                             NULL, 0, NI_NUMERICHOST)) {
                printf("uid=%u domain=%s address=%s\n", getuid(), argv[i], address);
            }
        }
        freeaddrinfo(answers);
    }
    return failed;
}
