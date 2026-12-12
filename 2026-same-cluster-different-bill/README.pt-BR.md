# Mesmo cluster, conta diferente

**Dispersão regional de preço de lista dos nós de Kubernetes gerenciado em AWS, Azure e OCI, com foco na América Latina**

Lucas Barros, pesquisador independente, Rio de Janeiro · ORCID [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

📄 Artigo (em inglês): [Barros-2026-Same-Cluster-Different-Bill.pdf](Barros-2026-Same-Cluster-Different-Bill.pdf) · DOI: https://doi.org/10.5281/zenodo.25134120

## A tese

Só a escolha da região muda muito o preço de um mesmo cluster Kubernetes, e de forma previsível: cada região funciona quase como um multiplicador fixo sobre todo o preço. O Brasil paga um dos maiores prêmios, e ele pesa mais na memória do que na CPU.

- São Paulo na AWS custa 59,3% a mais que a região de referência dos EUA, em todos os 698 tipos de máquina.
- Brazil South na Azure custa 59,5% a mais; Brazil Southeast chega a 107,4%.
- O prêmio é maior na memória (+69,1%) do que na CPU (+52,9%).
- Um cluster de 10 nós sai por US$ 1.545 por mês em us-east-1 e US$ 2.418 em São Paulo: uns US$ 10,5 mil a mais por ano.
- Na OCI o mesmo cluster custa US$ 832, igual em qualquer região.
- As regiões novas da América Latina são bem mais baratas que São Paulo (AWS México +5,0%, Chile +10,0%).
- No spot, São Paulo fica 37,1% mais barato que os EUA na AWS, mas segue mais caro na Azure (+40,6%).

## Por que importa

Para empresa brasileira, a região é uma das maiores alavancas de custo de um cluster, maior que muito ajuste fino de recursos. O artigo dá os números para decidir entre latência, residência de dados e preço, e mostra que o spot pode inverter a conta.

## Como foi feito

Instantâneo dos preços de lista públicos em 12/12/2026: API de preços da AWS (35 regiões, 21.384 preços), API de preços da Azure (68 regiões) e lista pública da Oracle, mais as taxas do plano de controle de EKS, AKS, GKE e OKE e os preços spot públicos. Nenhuma conta, chave ou fatura foi usada. Todos os números saem dos scripts publicados aqui.

## Licença

Artigo e dados: CC BY 4.0. Scripts: MIT.
