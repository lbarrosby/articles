#!/bin/bash
# Records versions, hashes and hardware of the lab VM.
echo "date: $(date -u +%FT%TZ)"
echo "kernel: $(uname -r)"
echo "os: $(. /etc/os-release; echo $PRETTY_NAME)"
echo "cpu: $(lscpu | sed -n 's/^Model name: *//p'), vcpus=$(nproc)"
echo "cpu_flags_avx2: $(grep -qw avx2 /proc/cpuinfo && echo yes || echo no)"
echo "mem_total: $(free -g | awk '/Mem/{print $2}') GiB"
echo "k3s: $(sudo k3s --version | head -1)"
echo "kubectl: $(kubectl version --client 2>/dev/null | head -1)"
echo "containerd: $(sudo k3s ctr version 2>/dev/null | grep -m1 Version)"
echo "llama.cpp: commit $(git -C ~/llm/src rev-parse HEAD) tag $(git -C ~/llm/src describe --tags)"
echo "python: $(python3 --version)"
for f in ~/llm/modelos/*.gguf; do echo "model: $(basename $f) sha256=$(sha256sum $f | cut -d' ' -f1) bytes=$(stat -c %s $f)"; done
python3 - <<'PY'
import struct, pathlib
for f in sorted(pathlib.Path.home().joinpath("llm/modelos").glob("*.gguf")):
    b = f.open("rb")
    magic, ver, nt, nkv = struct.unpack("<4sIQQ", b.read(24))
    def s():
        n, = struct.unpack("<Q", b.read(8)); return b.read(n).decode("utf8", "replace")
    def val(t):
        size = {0:1,1:1,2:2,3:2,4:4,5:4,6:4,7:1,10:8,11:8,12:8}
        if t == 8: return s()
        if t == 9:
            at, = struct.unpack("<I", b.read(4)); n, = struct.unpack("<Q", b.read(8))
            if at == 8:
                for _ in range(n): s()
            else: b.read(size[at]*n)
            return f"[array {n}]"
        fmt = {0:"<B",1:"<b",2:"<H",3:"<h",4:"<I",5:"<i",6:"<f",7:"<?",10:"<Q",11:"<q",12:"<d"}[t]
        return struct.unpack(fmt, b.read(size[t]))[0]
    want = {"general.name","general.file_type","general.size_label","general.basename","general.finetune"}
    got = {}
    for _ in range(nkv):
        k = s(); t, = struct.unpack("<I", b.read(4)); v = val(t)
        if k in want: got[k] = v
    print(f"gguf: {f.name} {got}")
PY
for i in alpine:latest nginx-unprivileged:1.25.3 python:3.12-slim; do echo "image: $(sudo k3s crictl images --digests | grep "${i%%:*}" | grep "${i##*:}" | awk '{print $1":"$2"@sha256:"$3}')"; done
