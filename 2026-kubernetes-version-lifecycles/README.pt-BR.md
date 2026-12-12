# Com que rapidez você precisa atualizar?

**Medição ao longo do tempo do ciclo de vida das versões do Kubernetes em cinco serviços gerenciados**

Lucas Barros, pesquisador independente, Rio de Janeiro · ORCID [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

📄 Artigo (em inglês): [Barros-2026-Kubernetes-Version-Lifecycles-Managed-Services.pdf](Barros-2026-Kubernetes-Version-Lifecycles-Managed-Services.pdf) · DOI: https://doi.org/10.5281/zenodo.25129015

## A tese

Os serviços gerenciados de Kubernetes (EKS, AKS, GKE, OKE e DOKS) passaram a liberar versões novas bem mais rápido, mas o tempo de suporte não aumentou. Resultado: quem opera cluster precisa fazer cerca de 3 upgrades de versão por ano, em qualquer provedor. Comprar suporte estendido dá fôlego, mas custa caro, e as datas de fim de suporte anunciadas não são fixas.

- O EKS levava 188 dias (mediana) para oferecer uma versão nova; hoje leva 42.
- Da versão 1.30 em diante: EKS 38 dias, DOKS 48, GKE 60, AKS 84 e OKE 90.
- O suporte padrão fica em torno de 12 meses (AKS, OKE) a 14 meses (EKS, GKE), contado a partir de quando o provedor libera a versão.
- O suporte estendido custa US$ 0,60 por hora contra US$ 0,10 do padrão: US$ 4.380 a mais por cluster por ano.
- 32 de 81 datas de fim de suporte (40%) mudaram antes de chegar, e 31 delas foram adiadas.

## Por que importa

Planejamento de upgrade costuma ser feito no susto, quando a versão está para vencer. O artigo mostra que o ritmo é previsível, cerca de 3 upgrades por ano, e que agrupar upgrades reduz o número de janelas de manutenção (cerca de uma por ano), mas aumenta o risco de cada janela. Também mostra que o suporte estendido deve ser tratado como custo, não como estratégia.

## Como foi feito

Reconstruímos os calendários oficiais de cada provedor a partir de 198 cópias datadas das páginas de documentação (Internet Archive e páginas atuais, de 2020 a 2026), extraímos 5.299 datas e cruzamos com as datas oficiais do Kubernetes. Todos os números do artigo saem dos scripts publicados aqui.

## Licença

Artigo e dados: CC BY 4.0. Scripts: MIT.
