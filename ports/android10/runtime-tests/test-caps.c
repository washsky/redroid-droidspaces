#include "droidspaces.h"
#include <stdarg.h>
#include "security/caps.c"
static unsigned long long dropped;
static int clear_count;
static const char *failure;
void ds_log_internal(const char *p,const char *c,int e,const char *f,...) {
 (void)p;(void)c;(void)e;(void)f;
}
void ds_die_internal(const char *f,...) { (void)f; _Exit(77); }
long capture_syscall(long number,...) {
 va_list ap;va_start(ap,number);
 (void)va_arg(ap,struct __user_cap_header_struct *);
 struct __user_cap_data_struct *caps=va_arg(ap,struct __user_cap_data_struct *);
 va_end(ap);
 if(number==SYS_capget) {
  if(!strcmp(failure,"getfail")) {errno=EPERM;return -1;}
  caps[0].effective=caps[0].permitted=caps[0].inheritable=0xffffffffu;
  caps[1].effective=caps[1].permitted=caps[1].inheritable=0x1ffu;
  return 0;
 }
 if(number==SYS_capset) {
  if(!strcmp(failure,"setfail")) {errno=EPERM;return -1;}
  if(caps[0].inheritable || caps[1].inheritable) abort();
  if(caps[0].effective!=0xffffffffu || caps[1].effective!=0x1ffu) abort();
  clear_count++;return 0;
 }
 abort();
}
int capture_prctl(int operation,...) {
 va_list ap;va_start(ap,operation);int cap=va_arg(ap,int);va_end(ap);
 if(operation!=PR_CAPBSET_DROP || cap<0 || cap>40) abort();
 if(!strcmp(failure,"dropfail")) {errno=EPERM;return -1;}
 dropped|=1ULL<<cap;return 0;
}
int main(int argc,char **argv) {
 failure=argc>1?argv[1]:"normal";
 if(strcmp(failure,"normal")) {
  ds_apply_capability_hardening(0,0,0);return 9;
 }
 const int base[] = {16,17,19,20,33,32,35,36,37,2,22,25,30,34};
 unsigned long long expected=0;
 for(size_t i=0;i<sizeof(base)/sizeof(base[0]);i++) expected|=1ULL<<base[i];
 struct {int hw,mask,sandbox;unsigned long long expect;} profiles[]={
  {0,0,0,expected},{0,0,1,expected&~(1ULL<<19)},
  {1,0,0,1ULL<<16},{0,DS_PRIV_NOCAPS,0,0},{1,DS_PRIV_NOCAPS,1,0}
 };
 for(size_t i=0;i<sizeof(profiles)/sizeof(profiles[0]);i++) {
  dropped=0;clear_count=0;
  ds_apply_capability_hardening(profiles[i].hw,profiles[i].mask,profiles[i].sandbox);
  if(dropped!=profiles[i].expect || clear_count!=1) return 10+(int)i;
 }
 puts("CAP_PROFILES_OK");return 0;
}
