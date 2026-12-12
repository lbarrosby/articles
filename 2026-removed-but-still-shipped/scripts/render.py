"""Shared helpers: removal table, chart download + `helm template`, result cache.

Every render result is cached in raw/renders.sqlite keyed by (chart URL,
target Kubernetes version), so the pipeline can be stopped and resumed.
"""
import json, os, re, sqlite3, subprocess, tempfile, threading, time, pathlib, urllib.parse
import requests, yaml

ROOT = pathlib.Path(os.environ.get("K8SD_ROOT", pathlib.Path(__file__).resolve().parents[1]))
HELM = str(ROOT / "bin" / "helm-k8sd")  # Helm v3.19.0 + build/helm-v3.19.0-k8sd.patch
HELM_STOCK = str(ROOT / "bin" / "helm")  # unpatched Helm v3.19.0 release binary
CAPS = pathlib.Path(__file__).resolve().parent / "capabilities"
UA = "k8s-research-crawler (academic, low rate)"
_db_lock = threading.Lock()
_host_lock = {}
_host_last = {}
HOST_GAP = float(os.environ.get("HOST_GAP", "0.3"))  # min seconds between downloads per host


def removal_table(path=pathlib.Path(__file__).resolve().parent / "removed_apis.csv"):
    """(apiVersion, kind) -> ('', 'v1.<removed>', replacement) from the official
    Kubernetes deprecation guide (scripts/removed_apis.csv, beta/GA APIs only)."""
    import csv
    t = {}
    for e in csv.DictReader(open(path)):
        t[(e["api_version"], e["kind"])] = ("", "v" + e["removed_in"], e["replacement"])
    return t


def minor(v):
    """'v1.22.0' -> 22"""
    m = re.match(r"v?1\.(\d+)", v or "")
    return int(m.group(1)) if m else None


def db():
    c = sqlite3.connect(ROOT / "raw" / "renders_v2.sqlite", check_same_thread=False, timeout=60)
    c.execute("create table if not exists renders(url text, kube text, status text, err text, objs text, ts real, primary key(url,kube))")
    return c


def cached(c, url, kube):
    with _db_lock:
        r = c.execute("select status, err, objs from renders where url=? and kube=?", (url, kube)).fetchone()
    if r:
        return {"status": r[0], "err": r[1], "objs": json.loads(r[2])}
    return None


def _polite(host):
    lk = _host_lock.setdefault(host, threading.Lock())
    with lk:
        gap = time.time() - _host_last.get(host, 0)
        if gap < HOST_GAP:
            time.sleep(HOST_GAP - gap)
        _host_last[host] = time.time()


_DOC = re.compile(r"^---\s*$", re.M)
_AV = re.compile(r"^apiVersion:\s*['\"]?([^\s'\"#]+)", re.M)
_K = re.compile(r"^kind:\s*['\"]?([^\s'\"#]+)", re.M)


def parse_objs(text):
    out = {}
    for doc in _DOC.split(text):
        a = _AV.search(doc); k = _K.search(doc)
        if a and k:
            key = a.group(1) + "|" + k.group(1)
            out[key] = out.get(key, 0) + 1
    return out


def classify(err):
    e = err.lower()
    if "chart requires kubeversion" in e:
        return "kube_incompatible"
    if "missing in charts/" in e or ("dependencies" in e and "missing" in e):
        return "missing_dependency"
    if "execution error" in e or "required" in e or "schema" in e:
        return "values_required"
    return "render_error"


def mem_available_mb():
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except OSError:
        pass
    return 10**6


def wait_for_memory(min_mb=1024):
    """Shared host: stop the process (exit code 75) when available memory is below min_mb.
    The runner (run_render2.sh) restarts the step when memory recovers; renders are cached."""
    if mem_available_mb() < min_mb:
        print("low memory, stopping", mem_available_mb(), "MB", flush=True)
        os._exit(75)


def render(c, url, kube, timeout=120):
    """Render chart archive `url` for Kubernetes `kube`. A kube value prefixed with
    'stock:' uses the unpatched Helm binary and its built-in API set (for comparison)."""
    r = cached(c, url, kube)
    if r is not None:
        return r
    wait_for_memory()
    res = {"status": "", "err": "", "objs": {}}
    if not url.lower().startswith(("http://", "https://")):
        res.update(status="oci_url", err=url[:300])  # OCI-hosted versions are out of scope
        with _db_lock:
            c.execute("insert or replace into renders values(?,?,?,?,?,?)",
                      (url, kube, res["status"], res["err"], "{}", time.time()))
            c.commit()
        return res
    with tempfile.TemporaryDirectory(prefix="k8sd-") as td:
        tgz = os.path.join(td, "c.tgz")
        try:
            _polite(urllib.parse.urlparse(url).netloc)
            with requests.get(url, timeout=60, stream=True, headers={"User-Agent": UA}) as resp:
                if resp.status_code != 200:
                    raise IOError(f"http {resp.status_code}")
                size = 0
                with open(tgz, "wb") as fh:
                    for chunk in resp.iter_content(65536):
                        size += len(chunk)
                        if size > 30 * 2**20:
                            raise IOError("too large")
                        fh.write(chunk)
        except Exception as e:  # noqa
            res.update(status="download_error", err=str(e)[:300])
        if not res["status"]:
            env = dict(os.environ, HELM_CACHE_HOME=td, HELM_CONFIG_HOME=td, HELM_DATA_HOME=td)
            if kube.startswith("stock:"):
                cmd = ["nice", "-n", "19", HELM_STOCK, "template", "r", tgz, "--include-crds",
                       "--namespace", "default", "--kube-version", kube[6:]]
            else:
                env["HELM_REPLACE_API_VERSIONS"] = "1"
                apis = [l for l in (CAPS / f"{kube}.txt").read_text().split() if l]
                cmd = ["nice", "-n", "19", HELM, "template", "r", tgz, "--include-crds", "--namespace", "default",
                       "--kube-version", kube, "--api-versions", ",".join(apis)]
            try:
                p = subprocess.run(cmd,
                                   capture_output=True, text=True, timeout=timeout, env=env)
                if p.returncode == 0:
                    res.update(status="ok", objs=parse_objs(p.stdout))
                else:
                    res.update(status=classify(p.stderr), err=p.stderr.strip()[-300:])
            except subprocess.TimeoutExpired:
                res.update(status="timeout")
    with _db_lock:
        c.execute("insert or replace into renders values(?,?,?,?,?,?)",
                  (url, kube, res["status"], res["err"], json.dumps(res["objs"]), time.time()))
        c.commit()
    return res


def removed_hits(objs, table, kube_minor):
    """APIs in a render that are no longer served at Kubernetes 1.<kube_minor>."""
    hits = []
    for key in objs:
        av, kind = key.split("|", 1)
        t = table.get((av, kind))
        if t and minor(t[1]) is not None and minor(t[1]) <= kube_minor:
            hits.append(key)
    return sorted(hits)
