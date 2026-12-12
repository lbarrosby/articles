# How Fast Must You Upgrade?

**A Longitudinal Measurement of Kubernetes Version Lifecycles on Five Managed Services**

Lucas Barros, Independent Researcher, Rio de Janeiro, Brazil · ORCID [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25129015.svg)](https://doi.org/10.5281/zenodo.25129015)

📄 Paper: [Barros-2026-Kubernetes-Version-Lifecycles-Managed-Services.pdf](Barros-2026-Kubernetes-Version-Lifecycles-Managed-Services.pdf) · Preprint on Zenodo: https://doi.org/10.5281/zenodo.25129015

Leia em português: [README.pt-BR.md](README.pt-BR.md)

## Thesis

Managed Kubernetes services now ship new versions much faster than they used to, but the support window did not grow. Staying supported costs about three minor upgrades per year on EKS, AKS, GKE, OKE and DOKS alike. Extended support buys time at a steep price, and the published end-of-support dates are not fixed: 40% of them moved before they arrived.

## Key results

| Finding | Number |
|---|---|
| EKS delay from upstream release to GA (median) | 188 days (1.16 to 1.21) → 42 days (1.22 onwards) |
| Delay for 1.30 onwards (median) | EKS 38, DOKS 48, GKE 60, AKS 84, OKE 90 days |
| Standard support, counted from provider GA | ~12 months (AKS, OKE) to ~14 months (EKS, GKE) |
| Extended support price | 0.60 vs. 0.10 USD per cluster-hour: +4,380 USD per cluster-year |
| Announced ends of standard support that changed | 32 of 81 (40%), 31 of them postponed |
| Minor upgrades needed per year | about 3, on every service |

Data: 198 dated copies of the providers' official calendar pages (2020 to 2026), 5,299 dated observations, collected on 2026-12-12.

## How to cite

```
Barros, L. (2026). How Fast Must You Upgrade? A Longitudinal Measurement of Kubernetes Version
Lifecycles on Five Managed Services (v1). Zenodo. https://doi.org/10.5281/zenodo.25129015
```

## License

Paper and data: CC BY 4.0. Scripts: MIT.
