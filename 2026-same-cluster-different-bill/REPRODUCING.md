# Same Cluster, Different Bill: artifact

Data and code for the paper "Same Cluster, Different Bill: Regional List-Price Dispersion of Managed Kubernetes Nodes on AWS, Azure and OCI, with a Focus on Latin America" (Lucas Barros, ORCID 0009-0001-8488-3597).

Snapshot date: 2026-12-12 (UTC). Every request is listed with UTC time and URL in `data/collection_log.csv`.

## Layout

- `scripts/collect_aws.py`: AWS Price List Bulk API, EC2 on-demand Linux prices for all standard commercial regions (regional CSV files are streamed and filtered, nothing large is stored) and EKS fees.
- `scripts/collect_azure.py`: Azure Retail Prices API, 13 VM series in every commercial region, plus AKS meters.
- `scripts/collect_misc.py`: Oracle price list API, AWS spot price feed, AWS Spot Instance Advisor data and the official EKS, AKS, GKE and OKE pricing pages (raw snapshots, not redistributed).
- `scripts/extract_raw.py`: turns the small raw snapshots into `data/oci_prices.csv`, `data/aws_spot_linux.csv` and `data/aws_spot_advisor.csv`.
- `scripts/analyze.py`: reads only `data/`, writes the derived tables in `data/`, the figures in `paper/fig/` and every number of the paper in `paper/gen/numbers.tex`.
- `data/`: filtered price tables (`aws_ec2_ondemand.csv`, `aws_eks.csv`, `azure_vm.csv`, `azure_aks.csv`, `oci_prices.csv`, `aws_spot_linux.csv`, `aws_spot_advisor.csv`), collection log, and derived results (`region_index.csv`, `unit_prices.csv`, `latam_premium.csv`, `reference_cluster.csv`, `spot_discount.csv`).
- `paper/`: LaTeX source (IEEEtran), generated numbers and tables, figures, bibliography and the reference check log.

## Reproduce the analysis from the released data

```
python3 scripts/analyze.py .
```

Requires Python 3.10+ with NumPy, SciPy and Matplotlib. The bootstrap uses a fixed seed, so the numbers are identical on re-run.

## Re-collect (new snapshot, numbers will differ)

```
mkdir -p data raw
nice python3 scripts/collect_aws.py data
nice python3 scripts/collect_azure.py data
nice python3 scripts/collect_misc.py raw data
python3 scripts/extract_raw.py .
python3 scripts/analyze.py .
```

Only public endpoints are used; no account or key is needed. The scripts pause between requests. The AWS step downloads several GB in total but streams it through `grep`, so disk use stays small.

## Scope and caveats

On-demand Linux list prices in USD, no savings plans, reservations or negotiated discounts. GCP node prices are not included (the catalog API needs a key); only the GKE cluster fee is used. Spot prices are a single snapshot. See the Threats to Validity section of the paper.

## License

Data and code: CC BY 4.0.
