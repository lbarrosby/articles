# Quanto custa uma NetworkPolicy?

**Medição intercalada do caminho iptables e do caminho eBPF do Cilium num cluster Kubernetes pequeno e virtualizado**

Lucas Barros, pesquisador independente, Rio de Janeiro · ORCID [0009-0001-8488-3597](https://orcid.org/0009-0001-8488-3597)

📄 Artigo (em inglês): [Barros-2026-NetworkPolicy-iptables-vs-eBPF.pdf](Barros-2026-NetworkPolicy-iptables-vs-eBPF.pdf) · DOI: https://doi.org/10.5281/zenodo.25126415

## A tese

O senso comum diz que aplicar NetworkPolicy com eBPF (Cilium) é mais rápido e escala melhor que o caminho tradicional com iptables. Num cluster pequeno e virtualizado, isso não se confirmou no tráfego:

- O eBPF não foi mais rápido: a vazão máxima caiu 11,9% e a latência mediana subiu 4,1%.
- Ele usou mais CPU e cerca de 300 MiB a mais de memória por nó.
- A vantagem real dele está no plano de controle: com 1.000 políticas, uma mudança de política passou a valer em cerca de metade do tempo (963 ms contra 1.803 ms).
- Até 1.000 políticas, nenhum dos dois caminhos ficou mais lento em conexões persistentes.
- A variação entre sessões num host compartilhado foi maior que qualquer diferença entre os caminhos. Medição de rede em ambiente compartilhado precisa registrar a contenção (steal) e intercalar as configurações, senão o resultado engana.

## Por que importa

Quem escolhe o CNI de um cluster costuma decidir pelo "eBPF é mais rápido". O artigo mostra que, em clusters pequenos, o ganho de desempenho no tráfego pode não existir e o custo de recursos é real. O motivo para escolher eBPF passa a ser outro: propagação de política mais rápida, observabilidade e recursos de L7.

## Como foi feito

- Cluster K3s de dois nós (2 vCPU cada) num servidor Proxmox compartilhado.
- Configuração A: pilha padrão do K3s (flannel VXLAN, kube-proxy em iptables, kube-router). Configuração B: Cilium 1.20.5 substituindo o kube-proxy.
- 0, 10, 100 e 1.000 políticas; latência, vazão, tempo de propagação, CPU e memória; Fortio 1.69.5.
- Sessões intercaladas na mesma noite, com reinstalação a cada troca, e descarte de rodadas com 5% ou mais de steal.
- Todos os números do texto saem do script de análise, a partir dos dados brutos publicados aqui.

## Conteúdo

Artigo em PDF, fonte LaTeX, dados brutos e derivados, script de análise e scripts do laboratório. Nomes de máquinas e endereços internos foram trocados por endereços de documentação.

## Licença

Artigo e dados: CC BY 4.0. Scripts: MIT.
