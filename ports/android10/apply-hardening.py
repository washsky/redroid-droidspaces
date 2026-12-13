#!/usr/bin/env python3
"""Port reviewed container fixes to the pinned Android 10 tree."""
from pathlib import Path
import argparse, subprocess, re, json, hashlib
ap=argparse.ArgumentParser()
ap.add_argument('--aosp',required=True)
ap.add_argument('--apply',action='store_true')
args=ap.parse_args()
root=Path(args.aosp).resolve()
out=Path(__file__).resolve().parent
projects=['system/core','frameworks/base','vendor/redroid']
heads={}
for rel in projects:
    p=root/rel
    if subprocess.check_output(['git','-C',str(p),'status','--porcelain'],text=True).strip():
        raise SystemExit('Refusing dirty project: '+rel)
    heads[rel]=subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()
files={}
def read(rel):
    if rel not in files: files[rel]=(root/rel).read_text()
    return files[rel]
def change(rel,old,new):
    s=read(rel)
    if s.count(old)!=1: raise RuntimeError('Unexpected source match: '+rel+' '+old[:65])
    files[rel]=s.replace(old,new)
def include(rel,name):
    s=read(rel)
    pos=s.index('\n#include ')
    files[rel]=s[:pos]+'\n#include "'+name+'"\n'+s[pos:]
marker='/system/etc/droidspaces-container'
files['system/core/init/droidspaces_compat.h']='''#pragma once
#include <unistd.h>
namespace android {
namespace init {
// This opt-in belongs only to the container image, never the phone's ROM.
inline bool DroidspacesContainer() {
    return access("/system/etc/droidspaces-container", F_OK) == 0;
}
}  // namespace init
}  // namespace android
'''
for rel in ['system/core/init/security.cpp','system/core/init/service.cpp',
            'system/core/init/capabilities.cpp','system/core/init/uevent_listener.cpp',
            'system/core/init/reboot_utils.cpp']:
    include(rel,'droidspaces_compat.h')
rel='system/core/init/security.cpp'
for name in ['SetMmapRndBitsAction','SetKptrRestrictAction']:
    s=read(rel)
    pat=r'(Result<Success> '+name+r'\(const BuiltinArguments&\) \{)'
    s,n=re.subn(pat,r'\1\n    if (DroidspacesContainer()) {\n        LOG(INFO) << "Droidspaces: leaving host-wide sysctl unchanged";\n        return Success();\n    }',s)
    if n!=1: raise RuntimeError('Missing security action '+name)
    files[rel]=s
rel='system/core/init/service.cpp'
change(rel,'''            LOG(FATAL) << StringPrintf("setrlimit(%d, {rlim_cur=%ld, rlim_max=%ld}) failed",
                                       rlimit.first, rlimit.second.rlim_cur, rlimit.second.rlim_max);''',
'''            if (DroidspacesContainer()) {
                PLOG(WARNING) << "Droidspaces: setrlimit rejected for " << name_;
            } else {
                LOG(FATAL) << StringPrintf("setrlimit(%d, {rlim_cur=%ld, rlim_max=%ld}) failed",
                                           rlimit.first, rlimit.second.rlim_cur, rlimit.second.rlim_max);
            }''')
change(rel,'            PLOG(FATAL) << "setpriority failed for " << name_;',
'''            if (DroidspacesContainer()) {
                PLOG(WARNING) << "Droidspaces: setpriority rejected for " << name_;
            } else {
                PLOG(FATAL) << "setpriority failed for " << name_;
            }''')
rel='system/core/init/capabilities.cpp'
change(rel,'bool SetCapsForExec(const CapSet& to_keep) {',
'''bool SetCapsForExec(const CapSet& requested) {
    CapSet to_keep = requested;
    if (DroidspacesContainer()) {
        for (size_t cap = 0; cap < to_keep.size(); ++cap) {
            if (!to_keep.test(cap)) continue;
            int available = prctl(PR_CAPBSET_READ, cap, 0, 0, 0);
            if (available < 0) {
                PLOG(ERROR) << "Droidspaces: cannot inspect capability " << cap;
                return false;
            }
            if (!available) {
                LOG(WARNING) << "Droidspaces: omitting unavailable service capability " << cap;
                to_keep.reset(cap);
            }
        }
    }''')
rel='system/core/init/uevent_listener.cpp'
change(rel,'''        LOG(FATAL) << "Could not open uevent socket";''',
'''        if (DroidspacesContainer()) {
            LOG(ERROR) << "Droidspaces: uevent socket unavailable";
        } else {
            LOG(FATAL) << "Could not open uevent socket";
        }''')
change(rel,'    fcntl(device_fd_, F_SETFL, O_NONBLOCK);',
'''    if (device_fd_ >= 0) fcntl(device_fd_, F_SETFL, O_NONBLOCK);''')
rel='system/core/libcutils/uevent.cpp'
change(rel,'''        if (setsockopt(s, SOL_SOCKET, SO_RCVBUFFORCE, &buf_sz, sizeof(buf_sz)) < 0) {''',
'''        if (setsockopt(s, SOL_SOCKET, SO_RCVBUFFORCE, &buf_sz, sizeof(buf_sz)) < 0 &&
            access("/system/etc/droidspaces-container", F_OK) != 0) {''')
rel='system/core/init/reboot_utils.cpp'
change(rel,'''void __attribute__((noreturn)) RebootSystem(unsigned int cmd, const std::string& rebootTarget) {''',
'''void __attribute__((noreturn)) RebootSystem(unsigned int cmd, const std::string& rebootTarget) {
    if (DroidspacesContainer()) {
        LOG(ERROR) << "Droidspaces: container init exited instead of rebooting the host";
        _exit(1);
    }''')
change(rel,'''void __attribute__((noreturn)) InitFatalReboot() {''',
'''void __attribute__((noreturn)) InitFatalReboot() {
    // Avoid fork/backtrace/reboot recovery when this init belongs to a container.
    if (DroidspacesContainer()) _exit(1);''')
rel='system/core/rootdir/init.rc'
s=read(rel); suppressed=[]
for line in s.splitlines():
    parts=line.split()
    if parts and parts[0] in ('write','chmod','chown') and any(
        p.startswith('/proc/sys/') and not p.startswith('/proc/sys/net/') or
        p=='/proc/sysrq-trigger' for p in parts[1:]):
        suppressed.append(line)
for line in suppressed:
    s=s.replace(line,'    # Droidspaces leaves host settings untouched: '+line.strip())
s=s.replace(' stats=global','')
files[rel]=s
rel='system/core/libcutils/ashmem-dev.cpp'
change(rel,'''    if (debug_log) {
        ALOGE("memfd_create(%s, %zd) success. fd=%d\\n", name, size, fd.get());''',
'''    if (fcntl(fd, F_ADD_SEALS, F_SEAL_GROW | F_SEAL_SHRINK) == -1) {
        ALOGE("memfd size seals failed: %s\\n", strerror(errno));
        return -1;
    }

    if (debug_log) {
        ALOGE("memfd_create(%s, %zd) success. fd=%d\\n", name, size, fd.get());''')
rel='system/core/libcutils/ashmem_test.cpp'
s=read(rel)
s=s.replace('#include <errno.h>','#include <errno.h>\n#include <fcntl.h>')
s+='''

// Fixed-size shared regions must stay fixed after transfer to another process.
TEST(AshmemTest, MemfdSizeSeals) {
    for (size_t size : {size_t{0}, size_t{1}, size_t{PAGE_SIZE}, size_t{PAGE_SIZE + 1}}) {
        unique_fd fd(ashmem_create_region("size-seals-test", size));
        ASSERT_GE(fd.get(), 0);
        int seals = fcntl(fd, F_GET_SEALS);
        if (seals == -1 && errno == EINVAL) {
            GTEST_SKIP() << "ashmem driver in use; memfd test not run";
        }
        ASSERT_GE(seals, 0);
        EXPECT_EQ(F_SEAL_GROW | F_SEAL_SHRINK, seals & (F_SEAL_GROW | F_SEAL_SHRINK));
        EXPECT_EQ(0, ftruncate(fd, size));
        errno = 0;
        EXPECT_EQ(-1, ftruncate(fd, size + 1));
        EXPECT_EQ(EPERM, errno);
        if (size) {
            errno = 0;
            EXPECT_EQ(-1, ftruncate(fd, size - 1));
            EXPECT_EQ(EPERM, errno);
        }
        unique_fd copy(dup(fd));
        ASSERT_GE(copy.get(), 0);
        EXPECT_EQ(seals, fcntl(copy, F_GET_SEALS));
    }
}
'''
files[rel]=s
rel='system/core/lmkd/lmkd.c'
change(rel, 'static int init(void) {\n    struct epoll_event epev;',
            'static int init(void) {\n    bool pressure_fallback = false;\n    struct epoll_event epev;')
change(rel, '        } else {\n            ALOGI("Using vmpressure for memory pressure detection");',
            '        } else if (!pressure_fallback) {\n            ALOGI("Using vmpressure for memory pressure detection");')
change(rel,'''static void ctrl_data_close(int dsock_idx) {
    struct epoll_event epev;''',
'''static void ctrl_data_close(int dsock_idx) {
    struct epoll_event epev;
    if (dsock_idx < 0 || dsock_idx >= MAX_DATA_CONN || data_sock[dsock_idx].sock < 0) return;''')
change(rel,'    maxevents--;\n\n    close(data_sock[dsock_idx].sock);',
'''    if (maxevents > 0) maxevents--;

    close(data_sock[dsock_idx].sock);''')
change(rel,'''        ctrl_data_close(free_dscock_idx);
        return;''',
'''        close(data_sock[free_dscock_idx].sock);
        data_sock[free_dscock_idx].sock = -1;
        return;''')
change(rel,'''            ALOGE("Kernel does not support memory pressure events or in-kernel low memory killer");
            return -1;''',
'''            ALOGE("Kernel does not support memory pressure events or in-kernel low memory killer");
            if (access("/system/etc/droidspaces-container", F_OK) != 0) return -1;
            pressure_fallback = true;
            ALOGW("Droidspaces: pressure monitoring incomplete; retaining control socket");''')
change(rel,'''            ALOGE("epoll_wait failed (errno=%d)", errno);
            continue;''',
'''            ALOGE("epoll_wait failed (errno=%d)", errno);
            if (errno == EINVAL && maxevents <= 0) {
                maxevents = 1;
                usleep(100000);
            }
            continue;''')
rel='frameworks/base/core/java/com/android/internal/os/ZygoteInit.java'
change(rel,'        capabilities &= ((long) data[0].effective) | (((long) data[1].effective) << 32);',
'''        // Bit 31 of the low word must not sign-extend into capabilities 32..63.
        capabilities &= Integer.toUnsignedLong(data[0].effective)
                | (Integer.toUnsignedLong(data[1].effective) << 32);''')
rel='frameworks/base/services/core/java/com/android/server/AlarmManagerService.java'
assert 'void deliverAlarmsLocked(' in read(rel)
change(rel,'            mHandler.sendMessageAtTime(msg, when);',
'''            mHandler.sendMessageDelayed(msg,
                    Math.max(0L, when - mInjector.getElapsedRealtime()));''')
s=read(rel); start=s.index('                case ALARM_EVENT: {'); end=s.index('                case SEND_NEXT_ALARM_CLOCK_CHANGED:',start)
s=s[:start]+'''                case ALARM_EVENT: {
                    // No kernel wake alarm driver: listeners still need the normal delivery path.
                    ArrayList<Alarm> triggerList = new ArrayList<Alarm>();
                    synchronized (mLock) {
                        final long nowELAPSED = mInjector.getElapsedRealtime();
                        triggerAlarmsLocked(triggerList, nowELAPSED);
                        deliverAlarmsLocked(triggerList, nowELAPSED);
                        rescheduleKernelAlarmsLocked();
                        updateNextAlarmClockLocked();
                    }
                    break;
                }

'''+s[end:]
files[rel]=s
rel='vendor/redroid/post-fs-data.redroid.sh'
files[rel]=read(rel)+'''
# Keep /proc intact; Droidspaces already supplies the container PID view.
if [ ! -c /dev/tty ]; then
    /system/bin/mknod -m 666 /dev/tty c 5 0 2>/dev/null || true
fi
'''
# Preserve the runtime's masks and private PTY, rather than covering them with new mounts.
include('system/core/init/first_stage_init.cpp','droidspaces_compat.h')
rel='system/core/init/first_stage_init.cpp'
for old in [
'    CHECKCALL(mount("devpts", "/dev/pts", "devpts", 0, NULL));',
'    CHECKCALL(mount("proc", "/proc", "proc", 0, "hidepid=2,gid=" MAKE_STR(AID_READPROC)));',
'    CHECKCALL(chmod("/proc/cmdline", 0440));',
'    CHECKCALL(mount("sysfs", "/sys", "sysfs", 0, NULL));',
'    CHECKCALL(mount("selinuxfs", "/sys/fs/selinux", "selinuxfs", 0, NULL));']:
    change(rel,old,'    if (!DroidspacesContainer()) {\n    '+old+'\n    }')

# The wrapper source is prepared beside this adapter and carries the reboot guard.
wrapper=out/'init-droidspaces-hardened.c'
if not wrapper.is_file(): raise RuntimeError('Missing audited init wrapper source')
files['vendor/redroid/droidspaces/init-droidspaces.c']=wrapper.read_text()
manifest={'base_heads':heads,'suppressed_host_sysctls':suppressed,'files':{}}
for rel,content in files.items():
    p=root/rel
    manifest['files'][rel]={'base_sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None,
                            'new_sha256':hashlib.sha256(content.encode()).hexdigest()}
print(json.dumps(manifest,indent=2))
if args.apply:
    for rel,content in files.items():
        p=root/rel; p.parent.mkdir(parents=True,exist_ok=True)
        tmp=p.with_name(p.name+'.droidspaces-new')
        tmp.write_text(content); tmp.replace(p)
    (out/'applied-plan.json').write_text(json.dumps(manifest,indent=2)+'\n')
