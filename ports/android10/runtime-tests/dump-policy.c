#include "droidspaces.h"
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stdarg.h>
#include "security/seccomp.c"
#include "security/seccomp_shims.c"

int get_kernel_version(int *major, int *minor) {
  *major = 4; *minor = 9; return 0;
}
void ds_log_internal(const char *p, const char *c, int e, const char *f, ...) {
  (void)p; (void)c; (void)e; (void)f;
}
void ds_die_internal(const char *f, ...) { (void)f; abort(); }
int capture_prctl(int operation, ...) {
  va_list ap; va_start(ap, operation);
  int mode = va_arg(ap, int);
  const struct sock_fprog *p = va_arg(ap, const struct sock_fprog *);
  va_end(ap);
  if (operation != PR_SET_SECCOMP || mode != SECCOMP_MODE_FILTER) abort();
  printf("LEN %u\n", p->len);
  for (unsigned int i = 0; i < p->len; i++)
    printf("%u %u %u %u\n", p->filter[i].code, p->filter[i].jt,
           p->filter[i].jf, p->filter[i].k);
  return 0;
}
int main(void) {
  puts("CASE minimal0"); if (ds_seccomp_apply_minimal(0,0)) return 1;
  puts("CASE minimal1"); if (ds_seccomp_apply_minimal(0,1)) return 1;
  puts("CASE keyring"); if (ds_seccomp_keyring_shim(0)) return 1;
  static const struct sock_filter mount_rules[] = {
    BPF_JUMP(BPF_JMP | BPF_JGE | BPF_K, __NR_open_tree, 0, 2),
    BPF_JUMP(BPF_JMP | BPF_JGT | BPF_K, __NR_fspick, 1, 0),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EPERM),
  };
  puts("CASE mount"); return install_rules(mount_rules,3,"test mount");
}
