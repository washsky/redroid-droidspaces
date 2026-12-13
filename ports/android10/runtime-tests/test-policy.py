#!/usr/bin/env python3
"""Evaluate the actual AArch64-generated filters without executing dangerous calls."""
from pathlib import Path
import json, struct

cases = {}
lengths = {}
current = None
for line in Path(__file__).with_name("policy.dump").read_text().splitlines():
    if line.startswith("CASE "):
        current = line.split()[1]
        cases[current] = []
    elif line.startswith("LEN "):
        lengths[current] = int(line.split()[1])
    elif current and line.strip():
        cases[current].append(tuple(map(int, line.split())))
assert set(cases) == {"minimal0", "minimal1", "keyring", "mount"}
assert all(len(code) == lengths[key] and len(code) > 0 for key,code in cases.items())
ALLOW, KILL, ERRNO = 0x7fff0000, 0x80000000, 0x50000
A64, ARM = 0xc00000b7, 0x40000028

def execute(code, arch, nr, args):
    data = struct.pack("<iIQ6Q", nr, arch, 0, *args)
    pc = 0
    acc = 0
    for _ in range(len(code)+1):
        op, jt, jf, value = code[pc]
        if op == 0x20:
            acc = struct.unpack_from("<I", data, value)[0]
            pc += 1
        elif op == 0x06:
            return value
        elif op == 0x05:
            pc += 1 + value
        elif op in (0x15, 0x25, 0x35, 0x45):
            condition = {0x15: acc == value, 0x25: acc > value,
                         0x35: acc >= value, 0x45: bool(acc & value)}[op]
            pc += 1 + (jt if condition else jf)
        else:
            raise AssertionError(("unsupported instruction", op))
        assert 0 <= pc < len(code), ("invalid jump", pc)
    raise AssertionError("filter did not terminate")

numbers = {
    A64: dict(modules={105,106,273}, kexec={104,294}, clone=220,
              unshare=97, clone3=435, socket=198, reboot=142,
              clocks={170,171,112,266}, keyctl=219),
    ARM: dict(modules={128,129,379}, kexec={347,401}, clone=120,
              unshare=337, clone3=435, socket=281, reboot=88,
              clocks={79,124,262,372,404,405}, keyctl=311),
}
def expected(case, arch, nr, args):
    if arch not in numbers:
        return KILL
    n = numbers[arch]
    if case == "keyring":
        return ERRNO|38 if nr == n["keyctl"] else ALLOW
    if case == "mount":
        return ERRNO|1 if 428 <= nr <= 433 else ALLOW
    if nr in n["modules"] | n["kexec"]:
        return KILL
    if case == "minimal0":
        if nr == n["clone3"]:
            return ERRNO|38
        if nr in {n["clone"],n["unshare"]} and args[0] & 0x10000000:
            return ERRNO|1
    if nr == n["socket"] and args[0] == 38:
        return ERRNO|1
    if nr == n["reboot"]:
        return ERRNO|1
    if nr in n["clocks"]:
        return ERRNO|1
    return ALLOW

vectors = [(0,0,0,0,0,0), (0x10000000,0,0,0,0,0),
           (38,0,0,0,0,0), (2,1,0,0,0,0),
           (0xdeadbeef,0xcafebabe,0,0,0,0),
           (0xdeadbeef,0,0,0,0,0), (0,0xcafebabe,0,0,0,0),
           (0xffffffff,0xffffffff,0,0,0,0)]
count = 0
for case, code in cases.items():
    for arch in (A64, ARM, 0xc000003e, 0):
        for nr in range(512):
            for args in vectors:
                actual = execute(code, arch, nr, args)
                want = expected(case, arch, nr, args)
                assert actual == want, (case,hex(arch),nr,args,hex(actual),hex(want))
                count += 1
result = dict(passed=True, cases=count,
              instruction_counts={key:len(value) for key,value in cases.items()},
              safety="BPF interpretation only; no module, kexec, clock or reboot syscall executed")
Path(__file__).with_name("policy-results.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result,indent=2))
