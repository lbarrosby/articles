#!/usr/bin/env python3
"""Generates the run plans (execution order) with a fixed seed. Output: scripts/lab/plans/*.txt"""
import random, os
SEED = 20261212
rng = random.Random(SEED)
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lab', 'plans')
os.makedirs(D, exist_ok=True)
# Plan A: default controller-manager configuration. Conditions interleaved in randomized blocks.
condA = [
    ('node-failure', 'default', ''),
    ('node-failure', 'tol10', 'TOL_S=10'),
    ('drain', 'nopdb', ''),
    ('drain', 'pdb', 'PDB_MAXUNAV=1'),
    ('drain', 'nopdb-graceful', 'DELAY_SHUTDOWN=5'),
    ('drain', 'pdb-graceful', 'PDB_MAXUNAV=1 DELAY_SHUTDOWN=5'),
    ('rollout', 'noprobe', 'READINESS=none'),
    ('rollout', 'probe', 'READINESS=http'),
    ('rollout', 'probe-graceful', 'READINESS=http DELAY_SHUTDOWN=5'),
]
with open(os.path.join(D, 'A.txt'), 'w') as f:
    f.write(f'# plan A, seed {SEED}\n')
    for rep in range(1, 11):
        blk = condA[:]; rng.shuffle(blk)
        for sc, c, v in blk:
            f.write(f'{sc} {c} {rep} {v}\n'.rstrip() + '\n')
# Plan B: controller-manager with node-monitor-grace-period=20s (set by lab/cm.sh before the plan).
with open(os.path.join(D, 'B.txt'), 'w') as f:
    f.write(f'# plan B, seed {SEED}; requires node-monitor-grace-period=20s\n')
    for rep in range(1, 11):
        blk = [('node-failure', 'cm20-tol10', 'TOL_S=10')] + ([('node-failure', 'cm20', '')] if rep <= 5 else [])
        rng.shuffle(blk)
        for sc, c, v in blk:
            f.write(f'{sc} {c} {rep} {v}\n'.rstrip() + '\n')
# Plan C: HPA step, metrics-server resolution 15 s (K3s default) vs 60 s (upstream flag default), alternating.
with open(os.path.join(D, 'C.txt'), 'w') as f:
    f.write(f'# plan C, seed {SEED}\n')
    for rep in range(1, 9):
        blk = ['ms15', 'ms60']; rng.shuffle(blk)
        for c in blk:
            f.write(f'@ bash /opt/k8s-tested-lab/lab/metrics-res.sh {c[2:]}s\n')
            f.write(f'hpa-step {c} {rep} PROBE_URL=http://192.0.2.11:30081/ STEP_RATE=6 STEP_S=240 HPA_MAX=6\n')
print(open(os.path.join(D, 'A.txt')).read()[:400])
# Master plan: A, switch grace period to 20 s, B, restore default, C.
with open(os.path.join(D, 'ALL.txt'), 'w') as f:
    f.write(open(os.path.join(D, 'A.txt')).read())
    f.write('@ bash /opt/k8s-tested-lab/lab/cm.sh 20s\n')
    f.write(open(os.path.join(D, 'B.txt')).read())
    f.write('@ bash /opt/k8s-tested-lab/lab/cm.sh default\n')
    f.write(open(os.path.join(D, 'C.txt')).read())
