#!/usr/bin/env python3
"""Step 0: API discovery sets that emulate a vanilla cluster of each target version.

`helm template` normally answers `.Capabilities.APIVersions.Has` from the client-go
scheme compiled into Helm, which still lists group/versions removed from the API server
(e.g. policy/v1beta1) and no group/version/kind entries at all. That makes charts that
probe the cluster pick the wrong branch. We instead derive, from the OpenAPI spec checked
into the Kubernetes repository at each release tag, the set of served resources, and pass
it to a patched Helm. Alpha APIs are dropped (disabled by default); the spec is generated with
all other APIs enabled, so beta APIs that are off by default since 1.24 are included (a small
over-approximation). The set is passed to a patched Helm (build/helm-v3.19.0-k8sd.patch) that replaces, instead of extending,
the default set when HELM_REPLACE_API_VERSIONS is set.

Output: scripts/capabilities/<version>.txt, one entry per line ("apps/v1", "apps/v1/Deployment", "v1", "v1/Pod").
Usage: 00_capabilities.py 1.16.0 1.22.0 ...
"""
import json, sys, pathlib, time, requests

OUT = pathlib.Path(__file__).resolve().parent / "capabilities"
OUT.mkdir(exist_ok=True)
for ver in sys.argv[1:]:
    url = f"https://raw.githubusercontent.com/kubernetes/kubernetes/v{ver}/api/openapi-spec/swagger.json"
    spec = requests.get(url, timeout=120).json()
    gvk = set()
    for path, ops in spec["paths"].items():
        for op in ops.values():
            if isinstance(op, dict) and "x-kubernetes-group-version-kind" in op:
                g = op["x-kubernetes-group-version-kind"]
                if g["kind"].endswith("List") or g["kind"] in ("Status", "WatchEvent", "DeleteOptions"):
                    continue
                if "alpha" in g["version"]:  # alpha APIs are disabled on a default cluster
                    continue
                gvk.add((g["group"], g["version"], g["kind"]))
    lines = set()
    for g, v, k in gvk:
        gv = f"{g}/{v}" if g else v
        lines.add(gv); lines.add(f"{gv}/{k}")
    (OUT / f"{ver}.txt").write_text("\n".join(sorted(lines)) + "\n")
    print(ver, len(gvk), "kinds", len({l for l in lines if l.count('/') <= 1 and not any(c.isupper() for c in l)}), "group/versions", flush=True)
    time.sleep(1)
