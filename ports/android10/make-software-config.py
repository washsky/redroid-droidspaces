#!/usr/bin/env python3
"""Print a standalone Android 10 software-rendered Droidspaces configuration."""
import argparse
import ipaddress
import re
import uuid

def render(name, address, port):
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,30}', name):
        raise ValueError('use a lowercase instance name of up to 31 characters')
    net = ipaddress.IPv4Network('172.28.0.0/16')
    ip = ipaddress.IPv4Address(address)
    if ip not in net or ip in (net.network_address, net.network_address + 1, net.broadcast_address):
        raise ValueError('choose a free address on the 172.28.0.0/16 Droidspaces bridge')
    if not 1024 <= port <= 65535:
        raise ValueError('use an unoccupied unprivileged TCP port')
    nodes = ['ashmem', 'binder', 'hwbinder', 'null', 'random', 'tty', 'urandom', 'vndbinder', 'zero']
    mounts = []
    for node in nodes:
        source = f'binderfs/{name}-{node}' if node.endswith('binder') else node
        mounts.append(f'/dev/{source}:/dev/{node}')
    return f"""name={name}
hostname={name}
rootfs_path=/data/local/Droidspaces/Containers/{name}/rootfs.img
disable_ipv6=1
enable_x11=0
enable_android_storage=0
enable_virgl=0
enable_pulseaudio=0
enable_anland=0
enable_hw_access=0
enable_gpu_mode=0
selinux_permissive=0
allow_sandboxing=1
allow_vts=0
allow_swap=0
volatile_mode=0
force_cgroupv1=0
memory_limit=2147483648
foreground=0
net_mode=nat
upstream_interfaces=wlan0
port_forwards={port}:5555/tcp
static_nat_ip={ip}
uuid={uuid.uuid4().hex}
custom_init=/init.droidspaces
bind_mounts={','.join(mounts)}
run_at_boot=0
use_sparse_image=1
sparse_image_size_gb=6"""

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('address')
    parser.add_argument('port', type=int)
    args = parser.parse_args()
    try:
        print(render(args.name, args.address, args.port))
    except ValueError as error:
        parser.error(str(error))
