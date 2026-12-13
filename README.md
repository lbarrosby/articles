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
| 2026 | [Do Kubernetes-Native Guardrails Contain Small LLM Operators?](2026-kubernetes-llm-guardrails/) | Small LLM agents with kubectl resolved only 3.6% of 387 injected incidents and 71 of 78 success claims were false; RBAC and admission policy did not reduce in-scope harm, but blocked every out-of-scope action, including prompt-injected namespace deletions. | Agentes LLM pequenos com kubectl resolveram só 3,6% de 387 incidentes, e 71 de 78 avisos de sucesso eram falsos; RBAC e política de admissão não reduziram o estrago dentro da permissão, mas barraram toda ação fora dela, inclusive apagar namespace por injeção de prompt. | DOI pending |
| 2026 | [Measured, Not Assumed](2026-measured-not-assumed/) | In 127 runs, after a node power-off the defaults took 348 s (median) to restore capacity, a 10 s toleration cut it to 60 s; a drain with PDB and graceful shutdown lost 0 requests against 225 without; a rollout without readiness probe lost 519 against 40. | Em 127 rodadas, depois de desligar um nó o padrão levou 348 s (mediana) para recuperar a capacidade, e uma toleration de 10 s baixou para 60 s; um drain com PDB e desligamento gracioso perdeu 0 requisições contra 225 sem; um rollout sem readiness probe perdeu 519 contra 40. | DOI pending |

## License · Licença

Papers and data: CC BY 4.0. Scripts: MIT.
