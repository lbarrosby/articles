# Same Cluster, Different Bill

**Regional List-Price Dispersion of Managed Kubernetes Nodes on AWS, Azure and OCI, with a Focus on Latin America**

Lucas Barros, Independent Researcher, Rio de Janeiro, Brazil · ORCID [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25134120.svg)](https://doi.org/10.5281/zenodo.25134120)

📄 Paper: [Barros-2026-Same-Cluster-Different-Bill.pdf](Barros-2026-Same-Cluster-Different-Bill.pdf) · Preprint on Zenodo: https://doi.org/10.5281/zenodo.25134120

Leia em português: [README.pt-BR.md](README.pt-BR.md)

## Thesis

The region alone changes the price of an identical Kubernetes cluster by a large and predictable amount: regional pricing behaves almost like one multiplier per region. Brazil pays one of the highest premiums, and it weighs more on memory than on CPU.

## Key results (public list prices, 2026-12-12)

| Finding | Number |
|---|---|
| São Paulo vs. US reference, AWS | +59.3% (all 698 instance types more expensive) |
| Brazil South vs. US reference, Azure | +59.5% (Brazil Southeast +107.4%) |
| Premium on memory vs. vCPU (Intel) | +69.1% vs. +52.9% |
| 10-node cluster, AWS us-east-1 vs. sa-east-1 | USD 1,545 vs. USD 2,418 per month |
| Same cluster on OCI | USD 832, same price in every region |
| Newer Latin American regions (AWS) | Mexico +5.0%, Chile +10.0% |
| Spot, São Paulo vs. us-east-1 | AWS −37.1% (inverts), Azure +40.6% |

## How to cite

```
Barros, L. (2026). Same Cluster, Different Bill: Regional List-Price Dispersion of Managed
Kubernetes Nodes on AWS, Azure and OCI, with a Focus on Latin America (v1). Zenodo.
https://doi.org/10.5281/zenodo.25134120
```

## License

Paper and data: CC BY 4.0. Scripts: MIT.
