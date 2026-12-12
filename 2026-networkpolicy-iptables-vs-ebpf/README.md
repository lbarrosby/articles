# What Does a NetworkPolicy Cost?

**An Interleaved Measurement of an iptables Data Path and Cilium's eBPF Data Path on a Small Virtualized Kubernetes Cluster**

Lucas Barros, Independent Researcher, Rio de Janeiro, Brazil · ORCID [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25126415.svg)](https://doi.org/10.5281/zenodo.25126415)

📄 Paper: [Barros-2026-NetworkPolicy-iptables-vs-eBPF.pdf](Barros-2026-NetworkPolicy-iptables-vs-eBPF.pdf) · Preprint on Zenodo: https://doi.org/10.5281/zenodo.25126415

Leia em português: [README.pt-BR.md](README.pt-BR.md)

## Thesis

The common advice is that eBPF-based NetworkPolicy enforcement is faster and scales better than the iptables path. On a small, virtualized K3s cluster, that did not hold for the data path. The eBPF path's real advantage was in the control plane: it applied policy changes about twice as fast at 1000 policies. Session-to-session variability on a shared host was larger than any data path difference.

## Key results (clean sessions, Cilium 1.20.5 vs. default K3s stack)

| Metric | iptables path | eBPF path (Cilium) | Difference |
|---|---|---|---|
| Median latency at 500 req/s, no policies | 1.47 ms | 1.53 ms | +4.1% |
| Maximum throughput, no policies | 10,294 req/s | 9,067 req/s | −11.9% |
| Policy propagation (allow), 1000 policies | 1,803 ms | 963 ms | −46.6% |
| Policy propagation (revoke), 1000 policies | 1,727 ms | 885 ms | −48.8% |
| Extra memory per node | | | ~300 MiB |

Up to 1000 policies, neither path slowed down measurably on persistent connections.

## Contents

| Path | What |
|---|---|
| `Barros-2026-NetworkPolicy-iptables-vs-eBPF.pdf` | the paper |
| `paper/` | LaTeX source; every number comes from `paper/gen/numbers.tex` |
| `scripts/analyze.py` | analysis (standard library only, deterministic) |
| `scripts/testbed/` | install, load and capture scripts used on the test bed |
| `data/raw/`, `data/derived/` | raw measurements and derived tables |
| `REPRODUCING.md` | how to reproduce |

Internal host names and private addresses were replaced with documentation addresses (192.0.2.0/24).

## How to cite

```
Barros, L. (2026). What Does a NetworkPolicy Cost? An Interleaved Measurement of an iptables
Data Path and Cilium's eBPF Data Path on a Small Virtualized Kubernetes Cluster (v1). Zenodo.
https://doi.org/10.5281/zenodo.25126415
```

## License

Paper and data: CC BY 4.0. Scripts: MIT.
