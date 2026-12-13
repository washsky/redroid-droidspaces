#include "droidspaces.h"
#include "security/seccomp.c"
void ds_log_internal(const char *p,const char *c,int e,const char *f,...) {
 (void)p;(void)c;(void)e;(void)f;
}
void ds_die_internal(const char *f,...) { (void)f; abort(); }
int main(int argc,char **argv) {
 if(argc!=2) return 2;
 if(prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)<0) return 3;
 if(ds_seccomp_apply_minimal(0,0)<0) return 4;
 if(getpid()<=0) return 5;
 errno=0;
 int fd=socket(38,SOCK_SEQPACKET,0);
 if(fd>=0 || errno!=EPERM) return 6;
 puts("AARCH64_FILTER_OK"); fflush(stdout);
 execl(argv[1],argv[1],(char *)NULL);
 return 7;
}
