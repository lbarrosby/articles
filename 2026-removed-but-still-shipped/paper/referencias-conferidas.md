# Referências conferidas

Conferência feita em 2026-12-12. Total no `references.bib`: 40 entradas (30 com DOI, 2 preprints arXiv, 8 páginas de documentação e ferramentas). Para cada entrada do `references.bib`, título, autores, ano e veículo foram conferidos na URL indicada.

- Entradas com DOI: metadados lidos do registro do DOI na API pública do Crossref (`https://api.crossref.org/works/<doi>`). Resumo lido no OpenAlex (`https://api.openalex.org/works/doi:<doi>`) ou no Crossref quando disponível. A saída bruta está em `refs-crossref.json` (busca por título) e no log da conversa (consulta direta por DOI).
- Preprints arXiv: página `arxiv.org/abs/<id>` lida.
- Documentação: página aberta e lida diretamente.

Limite da conferência: o texto completo (PDF) dos artigos NÃO foi lido. O artigo só descreve dos trabalhos o que consta do título ou do resumo. Onde não houve resumo disponível, a citação é só nominal (sem afirmação sobre o conteúdo além do título).

## Artigos com DOI

| chave | título | autores | ano | veículo | URL conferida | resumo lido |
|---|---|---|---|---|---|---|
| zerouali2023helm | Helm Charts for Kubernetes Applications: Evolution, Outdatedness and Security Risks | Ahmed Zerouali; Ruben Opdebeeck; Coen De Roover | 2023 | MSR 2023, pp. 523-533 | https://api.crossref.org/works/10.1109/MSR59073.2023.00078 | sim (OpenAlex) |
| minna2025helm | Analyzing and mitigating (with LLMs) the security misconfigurations of Helm charts from Artifact Hub | Francesco Minna; Fabio Massacci; Katja Tuma | 2025 | Empirical Software Engineering 30(5) | https://api.crossref.org/works/10.1007/s10664-025-10688-0 | sim (OpenAlex) |
| rahman2023manifests | Security Misconfigurations in Open Source Kubernetes Manifests: An Empirical Study | Akond Rahman; Shazibul Islam Shamim; Dibyendu Brinto Bose; Rahul Pandita | 2023 | ACM TOSEM 32(4), 1-36 | https://api.crossref.org/works/10.1145/3579639 | sim |
| eom2026scanners | An Empirical Study and Benchmark of Kubernetes Misconfiguration Scanners | Haeun Eom; Bohyun Suk; Sungjae Hwang | 2026 | Proc. ACM Softw. Eng. 3(ISSTA), 4720-4741 | https://api.crossref.org/works/10.1145/3832297 | sim (OpenAlex) |
| zhang2026defects | Configuration Defects in Kubernetes | Yue Zhang; Uchswas Paul; Marcelo d'Amorim; Akond Rahman | 2026 | IEEE TSE 52(3), 1125-1144 | https://api.crossref.org/works/10.1109/TSE.2026.3659785 | sim (OpenAlex) |
| destefanis2026mkr | Mining Kubernetes Repositories: The Cloud was Not Built in a Day | Giuseppe Destefanis; Silvia Bartolucci; Daniel Feitosa | 2026 | MSR 2026, 667-671 | https://api.crossref.org/works/10.1145/3793302.3793322 | sim (OpenAlex) |
| maarleveld2026debt | Evolving Kubernetes: A Technical Debt Perspective | Jesse Maarleveld; Giuseppe Destefanis; Daniel Feitosa | 2026 | MSR 2026, 14-25 | https://api.crossref.org/works/10.1145/3793302.3793335 | sim (OpenAlex) |
| zerouali2019formal | A formal framework for measuring technical lag in component repositories — and its application to npm | Ahmed Zerouali; Tom Mens; Jesus Gonzalez-Barahona; Alexandre Decan; Eleni Constantinou; Gregorio Robles | 2019 | J. Softw. Evol. Process 31(8) | https://api.crossref.org/works/10.1002/smr.2157 | sim |
| gonzalez2017techlag | Technical Lag in Software Compilations: Measuring How Outdated a Software Deployment Is | Jesus M. Gonzalez-Barahona; Paul Sherwood; Gregorio Robles; Daniel Izquierdo | 2017 | IFIP AICT (OSS 2017), 182-192 | https://api.crossref.org/works/10.1007/978-3-319-57735-7_17 | sim |
| zerouali2019docker | On the Relation between Outdated Docker Containers, Severity Vulnerabilities, and Bugs | Ahmed Zerouali; Tom Mens; Gregorio Robles; Jesus M. Gonzalez-Barahona | 2019 | SANER 2019, 491-501 | https://api.crossref.org/works/10.1109/SANER.2019.8668013 | sim |
| sawant2018deprecation | On the reaction to deprecation of clients of 4 + 1 popular Java APIs and the JDK | Anand Ashok Sawant; Romain Robbes; Alberto Bacchelli | 2018 (online 2017) | Empirical Software Engineering 23(4), 2158-2197 | https://api.crossref.org/works/10.1007/s10664-017-9554-9 | sim |
| robbes2012deprecation | How do developers react to API deprecation? The case of a Smalltalk ecosystem | Romain Robbes; Mircea Lungu; David Röthlisberger | 2012 | FSE 2012, 1-11 | https://api.crossref.org/works/10.1145/2393596.2393662 | sim |
| hora2015pharo | How do developers react to API evolution? The Pharo ecosystem case | Andre Hora; Romain Robbes; Nicolas Anquetil; Anne Etien; Stephane Ducasse; Marco Tulio Valente | 2015 | ICSME 2015, 251-260 | https://api.crossref.org/works/10.1109/ICSM.2015.7332471 | sim |
| brito2016replacement | Do Developers Deprecate APIs with Replacement Messages? A Large-Scale Analysis on Java Systems | Gleison Brito; Andre Hora; Marco Tulio Valente; Romain Robbes | 2016 | SANER 2016, 360-369 | https://api.crossref.org/works/10.1109/SANER.2016.99 | sim |
| yasmin2020rest | A First Look at the Deprecation of RESTful APIs: An Empirical Study | Jerin Yasmin; Yuan Tian; Jinqiu Yang | 2020 | ICSME 2020, 151-161 | https://api.crossref.org/works/10.1109/ICSME46990.2020.00024 | sim (OpenAlex) |
| bogart2021breaking | When and How to Make Breaking Changes: Policies and Practices in 18 Open Source Software Ecosystems | Chris Bogart; Christian Kästner; James Herbsleb; Ferdian Thung | 2021 | ACM TOSEM 30(4), 1-56 | https://api.crossref.org/works/10.1145/3447245 | sim |
| kula2018update | Do developers update their library dependencies? An empirical study on the impact of security advisories on library migration | Raula Gaikovina Kula; Daniel M. German; Ali Ouni; Takashi Ishio; Katsuro Inoue | 2018 (online 2017) | Empirical Software Engineering 23(1), 384-417 | https://api.crossref.org/works/10.1007/s10664-017-9521-5 | não (citação nominal) |
| chinthanet2021lags | Lags in the release, adoption, and propagation of npm vulnerability fixes | Bodin Chinthanet; Raula Gaikovina Kula; Shane McIntosh; Takashi Ishio; Akinori Ihara; Kenichi Matsumoto | 2021 | Empirical Software Engineering 26(3) | https://api.crossref.org/works/10.1007/s10664-021-09951-x | sim |
| hu2024golang | Empirical Analysis of Vulnerabilities Life Cycle in Golang Ecosystem | Jinchang Hu; Lyuye Zhang; Chengwei Liu; Sen Yang; Song Huang; Yang Liu | 2024 | ICSE 2024, 1-13 | https://api.crossref.org/works/10.1145/3597503.3639230 | sim |
| lamothe2021review | A Systematic Review of API Evolution Literature | Maxime Lamothe; Yann-Gaël Guéhéneuc; Weiyi Shang | 2021 | ACM Computing Surveys 54(8), 1-36 | https://api.crossref.org/works/10.1145/3470133 | sim |
| burns2016borg | Borg, Omega, and Kubernetes | Brendan Burns; Brian Grant; David Oppenheimer; Eric Brewer; John Wilkes | 2016 | CACM 59(5), 50-57 | https://api.crossref.org/works/10.1145/2890784 | sim |
| rahman2019sins | The Seven Sins: Security Smells in Infrastructure as Code Scripts | Akond Rahman; Chris Parnin; Laurie Williams | 2019 | ICSE 2019, 164-175 | https://api.crossref.org/works/10.1109/ICSE.2019.00033 | sim |
| zhang2021upgrade | Understanding and Detecting Software Upgrade Failures in Distributed Systems | Yongle Zhang; Junwen Yang; Zhuqi Jin; Utsav Sethi; Kirk Rodrigues; Shan Lu; Ding Yuan | 2021 | SOSP 2021, 116-131 | https://api.crossref.org/works/10.1145/3477132.3483577 | sim |
| kaplan1958 | Nonparametric Estimation from Incomplete Observations | E. L. Kaplan; Paul Meier | 1958 | JASA 53(282), 457-481 | https://api.crossref.org/works/10.1080/01621459.1958.10501452 | não (método clássico) |
| cox1972 | Regression Models and Life-Tables | D. R. Cox | 1972 | JRSS B 34(2), 187-202 | https://api.crossref.org/works/10.1111/j.2517-6161.1972.tb00899.x | não (método clássico) |
| wilson1927 | Probable Inference, the Law of Succession, and Statistical Inference | Edwin B. Wilson | 1927 | JASA 22(158), 209-212 | https://api.crossref.org/works/10.1080/01621459.1927.10502953 | não (método clássico) |
| liang1986gee | Longitudinal data analysis using generalized linear models | Kung-Yee Liang; Scott L. Zeger | 1986 | Biometrika 73(1), 13-22 | https://api.crossref.org/works/10.1093/biomet/73.1.13 | não (método clássico) |
| lin1989robust | The Robust Inference for the Cox Proportional Hazards Model | D. Y. Lin; L. J. Wei | 1989 | JASA 84(408), 1074-1078 | https://api.crossref.org/works/10.1080/01621459.1989.10478874 | não (método clássico) |
| davidson2019lifelines | lifelines: survival analysis in Python | Cameron Davidson-Pilon | 2019 | JOSS 4(40), 1317 | https://api.crossref.org/works/10.21105/joss.01317 | sim |
| seabold2010statsmodels | Statsmodels: Econometric and Statistical Modeling with Python | Skipper Seabold; Josef Perktold | 2010 | Proc. SciPy 2010, 92-96 | https://api.crossref.org/works/10.25080/Majora-92bf1922-011 | não (software) |

## Preprints

| chave | título | autores | ano | URL conferida | resumo lido |
|---|---|---|---|---|---|
| chen2023helmvuln | Why Not Mitigate Vulnerabilities in Helm Charts? | Yihao Chen; Jiahuei Lin; Bram Adams; Ahmed E. Hassan | 2023 (v1, 23/12/2023; sem journal ref) | https://arxiv.org/abs/2312.15350 | sim |
| spillner2019helmqa | Quality Assessment and Improvement of Helm Charts for Kubernetes-Based Cloud Applications | Josef Spillner | 2019 | https://api.openalex.org/works/doi:10.48550/arxiv.1901.00644 (registro arXiv via OpenAlex) | sim |

## Documentação e ferramentas (acessadas em 2026-12-12)

| chave | o que é | URL conferida |
|---|---|---|
| k8sdeprecationguide | Deprecated API Migration Guide (lista por release; base da tabela `scripts/removed_apis.csv`) | https://kubernetes.io/docs/reference/using-api/deprecation-guide/ |
| k8sdeprecationpolicy | Kubernetes Deprecation Policy (regra 4a: beta servido por 9 meses ou 3 releases após deprecação; GA não removido na major) | https://kubernetes.io/docs/reference/using-api/deprecation-policy/ |
| k8sreleases | Releases (mantidas: 1.37, 1.36, 1.35) | https://kubernetes.io/releases/ |
| helmk8sapis | Helm docs, Deprecated Kubernetes APIs (UPGRADE FAILED, auditar, mapkubeapis) | https://helm.sh/docs/topics/kubernetes_apis/ |
| helmchartfile | Helm docs, Charts (campo kubeVersion, validado na instalação) | https://helm.sh/docs/topics/charts/ |
| artifacthub | Artifact Hub e endpoint de busca usado na coleta | https://artifacthub.io/ e https://artifacthub.io/api/v1/packages/search |
| pluto | FairwindsOps/pluto, descrição "A cli tool to help discover deprecated apiVersions in Kubernetes"; versão 5.24.7 via API de releases do GitHub | https://github.com/FairwindsOps/pluto |
| mapkubeapis | helm/helm-mapkubeapis, descrição "Helm plugin which map deprecated or removed Kubernetes APIs in a release to supported APIs" | https://github.com/helm/helm-mapkubeapis |

## Candidatas descartadas

- Conferidas mas retiradas para manter o limite de 40 referências: `xu2024operator`, `decan2021semver`, `raemaekers2017semver`, `decan2018npmvuln`, `rahman2019mapping`, `henkel2020docker`, `cito2017docker`.

- `mantel1966logrank`, `fine1999competing`, `cliff1993dominance`, `efron1979bootstrap`: a busca por título no Crossref devolveu registros errados ou o método não foi usado; não entraram no .bib.
- Datas de release do Kubernetes: API do GitHub `repos/kubernetes/kubernetes/releases/tags/v1.X.0`, campo `published_at` (em `data/k8s_releases.json`).
