# Removida, mas ainda distribuída

**Como os Helm charts públicos acompanham as remoções de API do Kubernetes**

Lucas Barros, pesquisador independente, Rio de Janeiro · ORCID [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

📄 Artigo (em inglês): [Barros-2026-Removed-but-Still-Shipped.pdf](Barros-2026-Removed-but-Still-Shipped.pdf) · DOI: https://doi.org/10.5281/zenodo.25136605

## A tese

Uma parte relevante dos Helm charts públicos ainda gera APIs que o Kubernetes já removeu, e quase nada avisa o usuário antes de o deploy quebrar. O problema mora nos charts abandonados, e quando o Kubernetes remove uma API a correção demora meses ou nunca vem.

- 6,3% dos 12.539 charts testados geram uma API que o Kubernetes 1.35 não serve mais.
- Entre os charts ativos no último ano são 1,0%; entre os demais, 10,8%.
- Dez repositórios concentram metade dos charts afetados.
- Só 16,9% dos charts declaram a faixa de versões suportada, e quase nenhum põe limite superior, então o Helm aceita instalar quase todos os afetados.
- Na remoção da 1.22, 13,8% dos charts foram afetados; 63,4% deles nunca lançaram outra versão, e o resto corrigiu numa mediana de 166 dias.
- Na remoção da 1.25: 6,6% afetados, 55,9% sem correção, mediana de 274 dias.
- Charts de publisher verificado têm chance bem menor de quebrar (razão de chances 0,30), e charts mais populares corrigem mais rápido.

## Por que importa

Antes de atualizar um cluster, não basta olhar os manifestos próprios: os charts de terceiros quebram também, e o Helm não avisa. O artigo mostra onde o risco se concentra e quanto tempo esperar por uma correção do mantenedor.

## Como foi feito

Listagem dos 19.657 pacotes Helm do Artifact Hub, download do histórico de cada repositório HTTP (424.104 versões de chart) e renderização offline com `helm template`, simulando a descoberta de API de um cluster limpo de cada versão do Kubernetes (patch de 6 linhas no Helm, incluído). Cada objeto gerado foi comparado com a lista oficial de APIs removidas. Só dados públicos; nenhum cluster, conta ou token. Todos os números saem dos scripts publicados aqui.

## Licença

Artigo e dados: CC BY 4.0. Scripts: MIT. O patch do Helm segue a licença Apache 2.0 do Helm.
