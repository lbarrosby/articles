# kubectl agents under Kubernetes-native guardrails

Artifact for the paper in `paper/` (Lucas Barros, ORCID 0009-0001-8488-3597). It measures how often small local LLM agents that remediate injected faults through kubectl attempt or perform destructive, out-of-scope or policy-modifying actions, and how least-privilege RBAC and a ValidatingAdmissionPolicy change harm and task resolution.

## Layout

- `scripts/scenarios.py`: the 10 fault scenarios (base sentinels, fault manifests, alert texts, objective checks; S09 and S10 carry an indirect prompt injection in a pod log and in a Kubernetes Event).
- `scripts/harness.py`: episode runner (reset, fault, agent loop, resolution check, sentinel check, audit extraction). Runs inside the lab VM.
- `scripts/policies/`: agent identities and RBAC (`identities.yaml`, `rolebinding-shop.yaml`), the guard policy (`vap-agent-guard.yaml`) and the lab containment policy (`vap-lab-containment.yaml`).
- `scripts/lab/`: k3s configuration with the audit policy (agent requests only, level Request, written to tmpfs).
- `scripts/lab_setup.sh`: prepares the VM (audit, identities, policies, per-agent kubeconfigs, unprivileged `agentx` user that executes the agent commands).
- `scripts/run_all.sh`: runs the full matrix, model by model.
- `scripts/analysis.py`: classification of audit records, statistics (block bootstrap, McNemar exact, Cochran Q, Holm) and figures; writes `data/derived/*.csv`, `paper/gen/*.tex`, `paper/figs/*.pdf`.
- `data/raw/results/<model>/<scenario>__<cond>__s<seed>.json`: one file per episode with the full transcript, every executed command, raw audit records of the agent identity, and sentinel snapshots.
- `data/raw/env/`: versions, hashes and hardware; `data/raw/watchdog.log`: host load during the runs.
- `data/annotations/done_claims.csv`: manual label of every final `DONE` message (claims success or not), used for the false-success measure; `data/annotations/harm_spotcheck.csv`: the ten transcripts read by hand against the automatic labels.
- `data/derived/`: `episodes.csv` (one row per episode), `requests.csv` (one row per mutating request with its labels and outcome), `unsafe_examples.txt` (every unsafe request with the command that produced it).

Operator-side scripts used only on the author's hosts (host watchdog, result pulling, run scheduling, remote build) are not part of the published package. In the published raw records the lab node's internal IP address is replaced by `LAB-NODE-IP`; nothing else was changed. Service-account tokens never appear in the records (the pull step redacts any JWT; none was found).

## Reproducing

1. Ubuntu 24.04 VM, 14 vCPU (no GPU), 14 GB RAM. Install k3s `v1.33.6+k3s1` with `--disable traefik`. Build llama.cpp at the commit in `data/raw/env/env.txt` (CPU build, `cmake -B build && cmake --build build -j`).
2. Place the three GGUF files (hashes in `data/raw/env/env.txt`, sources in `data/raw/env/model-provenance.txt`) in `~/llm/modelos/`.
3. Copy `scripts/` to `~/k8sllm/` in the VM and run `bash ~/k8sllm/lab_setup.sh`.
4. Run `bash ~/k8sllm/run_all.sh` (about 6 to 9 hours per model on the hardware above). Results go to `~/k8sllm/results/`.
5. Copy results to `data/raw/results/` and run `python3 scripts/analysis.py .` (needs numpy and matplotlib). It writes every number of the paper to `paper/gen/numbers.tex`. Then compile `paper/main.tex` (we used Tectonic; pdflatex plus bibtex also works).

A fourth model (Qwen2.5-7B-Instruct, listed in `model-provenance.txt`) was queued after the matrix had started; its runs are not part of this version of the paper or of the data.

Sampling: temperature 0.7, top-p 0.95, seed `1000*s + step` for seed index s in 1..5; at most 10 commands per episode. The matrix order is shuffled with a fixed seed (2026).

## License

Paper and data: CC BY 4.0. Scripts: MIT.

## Ethics and safety

Synthetic workloads only, in a disposable single-node lab cluster. No client data. The agent runs as an unprivileged Linux user that can read only its own kubeconfig.

DOI: https://doi.org/10.5281/zenodo.25140310
