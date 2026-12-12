# NetworkPolicy cost: iptables path vs Cilium eBPF path (replication artifact)

Measurement study on a two-node K3s cluster (two 2-vCPU virtual machines on one shared Proxmox host).

- Configuration A: K3s default stack (flannel VXLAN, kube-proxy in iptables mode, embedded kube-router NetworkPolicy controller).
- Configuration B: same K3s version with those three parts disabled and Cilium (eBPF kube-proxy replacement, VXLAN tunnel).
- Levels: 0, 10, 100 and 1000 NetworkPolicy objects selecting the server pod.
- Per session and level: 5 fixed-rate Fortio runs (500 req/s, 8 connections, 30 s), 5 maximum-throughput runs (no rate limit, 16 connections, 30 s) and, for N > 0, 5 allow plus 5 revoke propagation measurements.

## Layout

```
data/raw/                      everything collected on the test bed (input of the analysis)
  <session>-np<N>/             lat-<r>.json, tput-<r>.json (Fortio JSON), prop-allow-<r>.json, prop-revoke-<r>.json
                               (probe samples: [unix time, 1 = request succeeded]), prop-*.meta.json (apply time,
                               result, host load; December sessions only), top_pods.json, runs.json
  B-l7/, B-tet/                extra configurations on the Cilium cluster (if present)
  resultados.csv               per-run CPU and memory, session A (2026-11-29)
  resultados-v2.csv            per-run CPU, memory, steal time and host load, December sessions
  propagacao.csv               propagation time per measurement, all sessions
  apply-times.txt              wall-clock time of kubectl apply for each policy set
  iptables-linhas-*.txt        iptables-save line counts (first line control-plane node, second line worker)
  iptables-save-*-np10-w1.txt  full iptables-save of the worker with 10 policies (configuration A)
  cilium-estado-*.txt, cilium-bpf-policy-*.txt   Cilium policy map dumps and counts (configuration B)
  env-*.txt, versoes-*.txt     environment and exact versions per session
  hostload.txt                 host load average sampled every 10 s during the December sessions
  host-observations.txt        hand-written notes on the contention episodes (other tenants anonymized)
  backup-windows.txt           scheduled backup (vzdump) windows of the hypervisor on 2026-12-12
  calibracao-prop.txt          calibration of the propagation harness (kubectl and SSH round-trip times)
  logs/                        stdout of every session and installation
data/derived/                  CSV tables written by scripts/analyze.py
data/backup-A-2026-11-29/      untouched copy of the test bed folder as found before the December sessions
scripts/analyze.py             analysis (Python 3 standard library only)
scripts/testbed/               scripts that ran on the test bed (see below)
paper/                         main.tex, references.bib, versions.tex, gen/ (generated numbers, tables, plot data)
paper/referencias-conferidas.md   where each reference was checked
```

## Sessions

| session | configuration | first run (UTC) | status |
|---|---|---|---|
| `A` | A | 2026-11-29 23:26 | historical session, guest kernel 6.8.0-142; no steal or host load recorded |
| `A2` | A | 2026-12-11 23:34 | clean (same installation as `A`, rebooted) |
| `B` | B | 2026-12-12 00:28 | clean (fresh installation) |
| `A3` | A | 2026-12-12 01:20 | clean (fresh installation) |
| `B2` | B | 2026-12-12 02:12 | disturbed: 17 of 40 runs with steal >= 5 % (other tenants of the host) |
| `B-l7`, `B-tet` | B + L7 policy / Tetragon | 2026-12-12 03:02 | extras on the `B2` installation, mostly contended, described only |
| `B3` | B | 2026-12-12 03:56 | disturbed: 12 of 40 runs with steal >= 5 % |
| `B4` | B | 2026-12-12 04:48 | clean (same installation as `B3`) |
| `BK`, `AK` | B, A without keep-alive | 2026-12-12 05:38, 06:03 | exploratory, contended, not analysed |

Rule (fixed after `B2`, before `B3`): a run is contended if steal time on either node is at least 5 % of vCPU time;
a session with no contended run is clean. `scripts/analyze.py` applies the rule and pools the clean sessions:
A2+A3 against B+B4. The disturbed sessions are reported separately with sensitivity analyses (`data/derived/sensitivity.csv`).
`data/raw/host-observations.txt` and `backup-windows.txt` document what was seen on the hypervisor.

## Reproducing the analysis

```
python3 scripts/analyze.py
```

No third-party package is needed. It reads `data/raw`, and rewrites `data/derived/*.csv` and `paper/gen/*`
(`numbers.tex` holds every number cited in the text; `tab_*.tex` the tables; `fig_*.dat` the plot data).
The bootstrap uses a fixed seed, so the output is deterministic.

## Building the paper

```
cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

or `tectonic main.tex` (the PDF in this folder was built with Tectonic 0.15.0). Requires the IEEEtran class, pgfplots and booktabs (all part of TeX Live).
Figures are drawn by pgfplots from `paper/gen/*.dat`; there are no image files.

## Reproducing the measurements

The scripts in `scripts/testbed/` are the ones that ran on the hypervisor host, which reaches the two virtual machines
over SSH (addresses and user are set in `s.sh`). They assume two Ubuntu 24.04 virtual machines with 2 vCPUs and 3 GB each.

| script | purpose |
|---|---|
| `instalar-A.sh` | uninstall, reboot both VMs, install K3s v1.33.6+k3s1 with its default network stack |
| `instalar-B.sh` | uninstall, reboot both VMs, install K3s without flannel, policy controller and kube-proxy, then Cilium via Helm |
| `esperar-vms.sh` | remove leftover CNI state, reboot both VMs, wait for SSH, trim freed disk blocks |
| `preparar-carga.sh` | deploy `workload.yaml` and `probe.yaml`, copy `sonda.py` to the control-plane node |
| `versoes.sh P` | record exact versions into `raw/versoes-P.txt` |
| `rodar.sh P` | one full session with prefix P (levels 0, 10, 100, 1000) |
| `bench.py` | Fortio runs for one level, plus CPU, memory, steal and host load per run |
| `propagacao.py`, `sonda.py` | policy propagation measurement and the probe loop |
| `politicas.py N` | generates the N NetworkPolicy objects |
| `hostload.sh` | samples the host load average every 10 s |
| `cadeia.sh` | chains installation and sessions (B, A3, B2, extras) |
| `final2.sh`, `final3.sh` | later stages as actually run: wait for a calm host, sessions B3 and B4, calibration, BK, AK |
| `calibrar-prop.sh` | calibration of the propagation harness |
| `rodar-ka0.sh`, `bench-ka0.py` | exploratory fixed-rate workload with one TCP connection per request |
| `extras-B.sh` | optional: Cilium L7 policy and Tetragon runs |

Order used in December 2026: `preparar-carga.sh`, `rodar.sh A2`, `instalar-B.sh`, `preparar-carga.sh`, `cadeia.sh runB instA runA3 instB runB2 extras`, `final2.sh` (interrupted after B3), `final3.sh`.
`data/raw/logs/log-cadeia.txt` and `log-final.txt` hold the timeline.

### Corrections made to the original scripts (all documented in the script headers)

The first session (A, 2026-11-29) was run with the scripts preserved in `data/backup-A-2026-11-29/`. For the December
sessions the following changes were made. None changes the load, the levels, the durations or the number of repetitions.

1. `propagacao.py` reads `/tmp/sonda.py` on the control-plane node, a file that disappears on reboot or reinstall. `preparar-carga.sh` now copies it.
2. `instalar-B.sh`: the virtual machines are rebooted after the uninstall (instead of only flushing iptables), the Cilium chart version is pinned after the first installation, the script waits for both nodes to be Ready, and the K3s join token is removed from `/tmp`.
3. `instalar-A.sh` is new (the original material had no script to install configuration A); its K3s arguments were read from the systemd units of the original installation.
4. `bench.py` additionally records steal time (from the `/proc/stat` readings it already took) and the host load average, and writes `runs.json` and `resultados-v2.csv`. CPU use is computed as before.
5. `propagacao.py` additionally writes a `.meta.json` file with the apply timestamp.
6. `rodar.sh` additionally dumps the worker's `iptables-save` (A) or Cilium policy maps (B) at N = 10 and records Cilium map sizes at every level.
7. `esperar-vms.sh` (new) reboots both VMs between installations and runs `fstrim`. Its first version also tried to delete `/run/cilium`, which printed thousands of harmless errors into `log-instalar-A3.txt` (removed from that log, noted at its end) and was dropped.

## Known limitations of the data

- Sessions `B2` and `B3`, the extras and `BK`/`AK` were hit by host contention. Nothing was deleted; the analysis flags them.
- Session `A` (2026-11-29) has no steal or host-load record and used an older guest kernel.
- Propagation times include the `kubectl` round trip (see `calibracao-prop.txt`); the calibration for configuration A was taken under contention.
- `paper/build.sh` is specific to the author's build machine and is not part of the artifact.
