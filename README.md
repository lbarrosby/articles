# Articles · Artigos

Research papers by **Lucas Barros**, SRE and platform engineer. Each folder holds the paper, the data, and the scripts that produce every number in it.

Artigos de pesquisa de **Lucas Barros**, engenheiro de SRE e plataforma. Cada pasta tem o artigo, os dados e os scripts que geram todos os números.

ORCID: [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

| Year | Paper | Thesis (EN) | Tese (PT) | DOI |
|---|---|---|---|---|
| 2026 | [What Does a NetworkPolicy Cost?](2026-networkpolicy-iptables-vs-ebpf/) | On a small virtualized cluster, the eBPF (Cilium) data path was not faster than iptables and used more CPU and memory; its advantage was faster policy propagation at 1000 policies. | Num cluster pequeno e virtualizado, o eBPF (Cilium) não foi mais rápido que o iptables no tráfego e gastou mais CPU e memória; a vantagem dele foi aplicar políticas mais rápido com 1.000 políticas. | [10.5281/zenodo.25126415](https://doi.org/10.5281/zenodo.25126415) |
| 2026 | [How Fast Must You Upgrade?](2026-kubernetes-version-lifecycles/) | Managed Kubernetes services ship new versions much faster, but support windows did not grow: staying supported costs about 3 upgrades per year on EKS, AKS, GKE, OKE and DOKS, and 40% of announced end-of-support dates moved. | Os serviços gerenciados liberam versões bem mais rápido, mas o suporte não aumentou: ficar suportado exige cerca de 3 upgrades por ano em EKS, AKS, GKE, OKE e DOKS, e 40% das datas de fim de suporte mudaram. | [10.5281/zenodo.25129015](https://doi.org/10.5281/zenodo.25129015) |
| 2026 | [Same Cluster, Different Bill](2026-same-cluster-different-bill/) | The region alone changes the price of the same Kubernetes cluster almost like a fixed multiplier; São Paulo pays +59% on AWS and Azure, more on memory than on CPU. | Só a região muda o preço do mesmo cluster quase como um multiplicador fixo; São Paulo paga +59% na AWS e na Azure, mais na memória que na CPU. | [10.5281/zenodo.25134120](https://doi.org/10.5281/zenodo.25134120) |
| 2026 | [Removed but Still Shipped](2026-removed-but-still-shipped/) | 6.3% of public Helm charts still emit an API that Kubernetes 1.35 no longer serves, mostly abandoned charts; after a removal, maintainers took a median of 5 to 9 months to migrate and over half never did. | 6,3% dos Helm charts públicos ainda geram uma API que o Kubernetes 1.35 não serve mais, quase todos abandonados; depois de uma remoção, a correção levou de 5 a 9 meses na mediana e mais da metade nunca corrigiu. | [10.5281/zenodo.25136605](https://doi.org/10.5281/zenodo.25136605) |

More papers in progress: Kubernetes and LLM agents, and Kubernetes tested on EKS, AKS and on-premises.

Outros artigos em andamento: agentes LLM e Kubernetes, e Kubernetes testado em EKS, AKS e on-premise.

## License · Licença

Papers and data: CC BY 4.0. Scripts: MIT.
