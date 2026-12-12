# Removed but still shipped: Kubernetes API removals and public Helm charts

📄 Paper: [Barros-2026-Removed-but-Still-Shipped.pdf](Barros-2026-Removed-but-Still-Shipped.pdf) · DOI: https://doi.org/10.5281/zenodo.25136605 · [Português](README.pt-BR.md)

Replication package for the paper by Lucas Barros (ORCID 0009-0001-8488-3597).

Everything here is built from public data: the Artifact Hub search API, the `index.yaml`
of each public Helm repository, and the chart archives those indexes point to. No cluster,
account or token is needed.

## Layout

- `scripts/` collection and analysis code
  - `00_capabilities.py` API discovery sets of a vanilla cluster per target release (from the OpenAPI spec at each Kubernetes tag), stored in `scripts/capabilities/`
  - `helm-v3.19.0-k8sd.patch` six-line patch to Helm v3.19.0 so that `--api-versions` replaces the built-in API set when `HELM_REPLACE_API_VERSIONS` is set
  - `01_artifacthub.py` enumerate all Helm packages on Artifact Hub (paged, with pauses)
  - `02_indexes.py` download every HTTP repository `index.yaml`, flatten to one row per chart version
  - `render.py` shared code: download a chart archive, run `helm template`, extract `apiVersion`/`kind`, cache results
  - `removed_apis.csv` removal table transcribed from the official Kubernetes deprecation guide
  - `03_cross_section.py` RQ1/RQ2: render the latest version of every chart for Kubernetes 1.35.0
  - `wavelib.py`, `04_waves.py` RQ3: baseline and first migrated version per removal wave (1.16, 1.22, 1.25)
  - `05_monotonic.py` validation: renders every post-removal version of a random sample
  - `06_analyze.py` every number (`paper/gen/numbers.tex`), table and figure of the paper
  - `07_stock_vs_emulated.py` re-renders a random sample with the unpatched Helm to measure the effect of the emulated discovery
  - `run_render.sh` runs steps 3, 7, 4 and 5 in sequence; `run_render2.sh` re-runs steps 4 and 5 (the published data come from it, after a cap on linear scans was added)
  - `versions.txt` exact tool versions
- `data/` derived data (see below)
- `paper/` LaTeX source, generated numbers and figures, `main.pdf`

## Data files

- `data/repos.csv` one row per repository: URL, index status, number of entries
- `data/k8s_releases.json` publication date of each Kubernetes release used (GitHub API)
- `data/cross_section_1.35.0.jsonl.gz` one row per package: metadata, render status, emitted (apiVersion|kind) counts, removed pairs
- `data/wave_<W>.jsonl.gz` one row per chart in the cohort of wave W
- `data/monotonic_<W>.jsonl.gz` validation sample
- `data/derived/` CSV tables behind the figures and `numbers.json`

The raw downloads (Artifact Hub listing, repository indexes and the render cache
`raw/renders.sqlite`) are not included because of size; they are re-created by the scripts.

## How to reproduce

Requirements: Linux, Python 3.12, Go 1.24.7 (only to build the patched Helm).

```
python3 -m venv .venv && .venv/bin/pip install pandas scipy statsmodels lifelines matplotlib pyyaml requests
mkdir -p bin raw data build && curl -sL https://get.helm.sh/helm-v3.19.0-linux-amd64.tar.gz | tar xz --strip-components=1 -C bin linux-amd64/helm
git clone --depth 1 --branch v3.19.0 https://github.com/helm/helm.git build/helm
(cd build/helm && git apply ../../scripts/helm-v3.19.0-k8sd.patch && go build -trimpath -o ../../bin/helm-k8sd ./cmd/helm)
.venv/bin/python scripts/00_capabilities.py 1.16.0 1.22.0 1.25.0 1.28.0 1.31.0 1.35.0
.venv/bin/python scripts/01_artifacthub.py raw
.venv/bin/python scripts/02_indexes.py raw data
cp <this package>/data/k8s_releases.json data/
scripts/run_render.sh
.venv/bin/python scripts/06_analyze.py 2026-12-12
```

A new collection will differ from ours, because Artifact Hub, the repositories and their
indexes change every day. To re-run only the analysis on our derived data, copy `data/` and
run `06_analyze.py` (it also needs `raw/artifacthub_packages.jsonl` and `raw/artifacthub_meta.json`,
which are included in `data/raw-meta/` of the archive).

## Ethics and politeness

Requests to Artifact Hub were paged with 1.5 s pauses; chart downloads were limited to two
concurrent renders with a minimum gap per host. Results are reported in aggregate; no chart
or maintainer is singled out.

## License

Code and derived data: CC BY 4.0.
