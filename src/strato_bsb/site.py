"""Gera o site Quarto (relatorio/*.qmd) a partir dos resultados e prepara a previsão diária.

Fluxo:  uv run python -m strato_bsb.site   →  relatorio/*.qmd + figuras + mapas
        uv run quarto render relatorio      →  site/ (publicado no GitHub Pages)

Os números do texto são lidos dos JSON em results/, então o relatório nunca fica desatualizado em
relação ao código. O layout segue o template oficial do Projeto Final do FTL (introdução, revisão,
metodologia com dados/ETL/modelo/treino/validação cruzada/avaliação, deploy, código e produto final).
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

from .climatologia import SITIO_PADRAO

RAIZ = Path(__file__).resolve().parents[2]
REL = RAIZ / "relatorio"
REPO = "https://github.com/lizestrela/strato-bsb"
SITE_URL = "https://lizestrela.github.io/strato-bsb"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
AVISO = ("Ferramenta acadêmica de planejamento. Não substitui as autorizações e coordenações exigidas pelo "
         "DECEA para lançamento de balões livres não tripulados nem a análise de segurança da missão.")


def _mil(n):
    return f"{int(n):,}".replace(",", ".")


def br(x, d=1):
    if x is None:
        return "—"
    return f"{x:.{d}f}".replace(".", ",")


def _ler(p, padrao=None):
    f = RAIZ / p
    return json.loads(f.read_text()) if f.exists() else (padrao if padrao is not None else {})


def _clim():
    cands = sorted((RAIZ / "results" / "climatologia").glob(f"climatologia_{SITIO_PADRAO}_*_*.json"))
    if cands:
        return json.loads(cands[-1].read_text())
    return _ler(f"results/climatologia/climatologia_{SITIO_PADRAO}_2025.json")


# ----------------------------------------------------------------------------- arquivos fixos do Quarto
QUARTO_YML = f"""project:
  type: website
  output-dir: ../site
  render:
    - index.qmd
    - relatorio.qmd
    - previsao.qmd
    - mapas.qmd
    - dados.qmd
  resources:
    - mapas/
    - slides/
    - figuras/

lang: pt-BR

website:
  title: "StratoBSB"
  site-url: {SITE_URL}
  repo-url: {REPO}
  repo-actions: [source, issue]
  page-navigation: true
  navbar:
    left:
      - href: index.qmd
        text: Início
      - href: relatorio.qmd
        text: Relatório
      - href: previsao.qmd
        text: Previsão de hoje
      - href: mapas.qmd
        text: Mapas
      - href: dados.qmd
        text: Dados e código
      - href: slides/index.html
        text: Slides
    right:
      - icon: github
        href: {REPO}
  page-footer:
    left: "Liz Stella Cunha Bernardes Monteiro · FTL Brasil 2026 — Space Tech Bootcamp · código MIT"
    right: "{AVISO}"

format:
  html:
    theme: cosmo
    css: estilo.css
    toc: true
    toc-depth: 3
    number-sections: false
    fig-cap-location: bottom
    smooth-scroll: true
    link-external-newwindow: true

bibliography: referencias.bib
csl: abnt.csl
"""

ESTILO = """
.destaques { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:12px; margin:1rem 0 1.5rem; }
.destaques div { border:1px solid #dee2e6; border-radius:8px; padding:12px 14px; }
.destaques b { display:block; font-size:1.7rem; color:#1B3A6B; line-height:1.15; }
.destaques span { color:#5f6672; font-size:.9rem; }
iframe.mapa { width:100%; height:560px; border:1px solid #dee2e6; border-radius:8px; }
table { font-size:.92rem; }
"""


def _destaques(itens):
    return "::: {.destaques}\n" + "\n".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in itens) + "\n:::\n"


# ----------------------------------------------------------------------------- páginas
def pagina_inicio(c):
    return f"""---
title: "StratoBSB"
subtitle: "Onde o balão vai cair? Previsão probabilística de pouso de balões estratosféricos no Distrito Federal, validada com radiossondas reais"
toc: false
---

Balões estratosféricos sobem a cerca de 30 km, estouram e descem de paraquedas, derivando dezenas de
quilômetros com o vento. O **StratoBSB** responde, com incerteza calibrada, a três perguntas do
[Distrito Espacial](https://www.unb.br) (LASE/UnB + AEB): *onde o balão vai cair amanhã*, *em que época do ano
é mais seguro lançar* e *quão confiável é essa previsão*.

{_destaques([
    (f"{br(c['br']['simulador_gfs']['mediana_km'])} km", f"erro mediano de pouso em {c['br']['voos_validados']} voos reais de {c['br']['sitios']} sítios (deriva típica de {br(c['br']['deriva_obs_mediana_km'], 0)} km)"),
    (f"{c['igra_n']:,}".replace(",", "."), "radiossondagens oficiais de Brasília (2013–2026) usadas para medir e corrigir o erro do vento"),
    (f"{br(c['lead'].get('24', {}).get('mediana_km'))}→{br(c['lead'].get('120', {}).get('mediana_km'))} km", "erro da previsão de 1 a 5 dias de antecedência"),
    (f"{c['clim_anos']}", f"anos de ERA5 na climatologia ({c['clim_n']:,} pousos simulados)".replace(",", ".")),
])}

**Comece por aqui:** a [previsão de hoje](previsao.qmd) (atualizada todo dia pelo GitHub Actions), o
[relatório completo](relatorio.qmd), os [mapas interativos](mapas.qmd) e os [slides](slides/index.html).

![Previsão mais recente para lançamentos da UnB (campus Darcy Ribeiro)](figuras/previsao.png){{width=70%}}

::: {{.callout-note}}
## Como foi feito, em uma frase
Um simulador físico (subida, estouro e descida com Runge-Kutta 4) alimentado pelo vento do GFS e do ERA5,
validado contra trajetórias GNSS reais do SondeHub, com incerteza calibrada por Monte Carlo, correção
estatística do vento treinada com radiossondas (IGRA) e uma camada SIG de risco em hexágonos H3.
:::

{AVISO}
"""


def pagina_relatorio(c):
    dfv, brv, lead, ml_g, ml_e, cli, ris = c["df"], c["br"], c["lead"], c["ml_gfs"], c["ml_era5"], c["clim"], c["risco"]
    reg = brv.get("por_regiao", {})
    linhas_reg = "\n".join(
        f"| {r} | {v['n']} | {br(v.get('deriva_mediana_km'), 0)} | {br(v['mediana_km'])} | {br(v['p90_km'])} |"
        for r, v in sorted(reg.items(), key=lambda kv: -kv[1]["n"]))
    linhas_lead = "\n".join(
        f"| {'análise (0 h)' if k == '0' else f'{int(k) // 24} dia(s)'} | {v['n']} | {br(v['mediana_km'])} | {br(v['p90_km'])} | {br(v['ruido_calibrado_ms'])} |"
        for k, v in sorted(lead.items(), key=lambda kv: int(kv[0])))

    def tab_ml(m):
        if not m:
            return "*(resultado ainda não gerado)*"
        esc = m["modelo_escolhido_pela_cv"]
        lin = "\n".join(
            f"| {'**' + n + '**' if n == esc else n} | {br(v['rmse_vetorial_ms'], 2)} | {br(v['mae_u_ms'], 2)} | {br(v['mae_v_ms'], 2)} | {br(v['r2_residuo_u'], 3)} | {br(v['r2_residuo_v'], 3)} |"
            for n, v in m["modelos"].items())
        return ("| Modelo | RMSE vetorial (m/s) | MAE u (m/s) | MAE v (m/s) | R² resíduo u | R² resíduo v |\n|---|---|---|---|---|---|\n" + lin)

    def tab_hp(m):
        if not m:
            return ""
        lin = []
        for n, h in m["hiperparametros"].items():
            grade = "; ".join(f"`{k.split('__')[-1]}` ∈ {v}" for k, v in h["grade"].items())
            melhor = ", ".join(f"{k.split('__')[-1]}={v}" for k, v in h["ru"]["melhores"].items())
            lin.append(f"| {n} | {grade} | {melhor} | {br(h['ru']['rmse_cv_ms'], 2)} / {br(h['rv']['rmse_cv_ms'], 2)} |")
        return ("| Modelo | Grade de busca | Melhor (componente u) | RMSE CV u / v (m/s) |\n|---|---|---|---|\n" + "\n".join(lin))

    def deriva_ml(m):
        if not m:
            return ""
        t = m["erro_deriva_subida_teste"]
        esc = m["modelo_escolhido_pela_cv"]
        return (f"erro mediano da deriva na subida de **{br(t['cru']['mediana_km'])} km** com o vento cru, "
                f"{br(t['vies']['mediana_km'])} km com a correção de viés por camada e "
                f"{br(t[esc]['mediana_km'])} km com o {esc} ({t['sondagens']} sondagens de teste; deriva observada mediana "
                f"{br(t['deriva_subida_obs_mediana_km'])} km)")

    imp = ""
    if ml_g:
        top = list(ml_g["importancia_permutacao_u"].items())[:4]
        imp = ", ".join(f"`{k}`" for k, _ in top)
    cal = brv.get("calibracao_ruido_vento", {})
    c1 = cal.get("1", {})
    c2 = cal.get("2", {})
    meses_rec = ", ".join(MESES[m - 1] for m in ris.get("meses_recomendados", []))
    vd = cli.get("vento_diario", {})
    mes_max = max(vd, key=lambda m: vd[m]["distancia_mediana_km"]) if vd else "jun"
    mes_min = min(vd, key=lambda m: vd[m]["distancia_mediana_km"]) if vd else "out"
    nomes_mes = dict(zip(MESES, ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                                 "setembro", "outubro", "novembro", "dezembro"]))
    jun, out = vd.get(mes_max, {}), vd.get(mes_min, {})
    corr_qbo = cli.get("correlacao_anomalia_leste_qbo30")
    ganho_br = 100 * (1 - brv["simulador_gfs"]["mediana_km"] / brv["persistencia_por_sitio"]["mediana_km"])
    ganho_df = 100 * (1 - dfv["simulador_gfs"]["mediana_km"] / dfv["persistencia_deriva_media"]["mediana_km"])
    anos = cli.get("anos", [2025, 2025])
    return f"""---
title: "Relatório técnico"
subtitle: "StratoBSB — previsão probabilística de trajetória e zona de pouso de balões estratosféricos"
author: "Liz Stella Cunha Bernardes Monteiro"
date: "{dt.date.today():%Y-%m-%d}"
date-format: long
number-sections: true
---

::: {{.callout-tip}}
## Resumo
O StratoBSB prevê onde cai um balão estratosférico lançado no Distrito Federal e com que incerteza.
Um simulador físico (RK4, vento do GFS/ERA5) foi validado em **{brv['voos_validados']} voos reais** de radiossonda
de {brv['sitios']} sítios da América do Sul (SondeHub): erro mediano de **{br(brv['simulador_gfs']['mediana_km'])} km**
para derivas de {br(brv['deriva_obs_mediana_km'], 0)} km ({ganho_br:.0f}% menor que a persistência). Com previsão de 1 a 5 dias
o erro sobe de {br(lead.get('24', {}).get('mediana_km'))} para {br(lead.get('120', {}).get('mediana_km'))} km, e o ruído
de vento do Monte Carlo foi calibrado para cada antecedência. Um modelo de aprendizado de máquina treinado com
**{_mil(c['igra_n'])} radiossondagens oficiais de Brasília (IGRA)** corrige o vento do modelo; o ganho é pequeno, o que mostra que o erro
restante é aleatório e deve ser tratado como incerteza. A climatologia de {anos[0]}–{anos[1]} e uma camada SIG em hexágonos H3
(ESA WorldCover, Copernicus DEM, população Kontur e aeródromos) indicam os meses mais seguros para lançar ({meses_rec}).
:::

# Introdução e importância

O [Distrito Espacial](https://www.unb.br) (LASE/UnB em parceria com a AEB) lança balões estratosféricos com cargas
educacionais e científicas a partir do DF. O balão sobe a ~5 m/s, estoura entre 25 e 32 km e desce de paraquedas;
nesse tempo (2–3 h) o vento o leva por dezenas de quilômetros. **O ponto de pouso decide a segurança** (área urbana,
rodovias, o Aeroporto de Brasília e dezenas de pistas de pouso na região) **e a chance de recuperar a carga**.
Os preditores públicos dão uma única trajetória, sem incerteza, e não foram validados com dados brasileiros.

**Problema.** Prever, com dias de antecedência, a região onde o balão cai e a probabilidade associada.
**Tarefa.** (i) simular a trajetória com o vento de modelos numéricos; (ii) medir o erro com voos reais;
(iii) calibrar a incerteza; (iv) corrigir o vento com aprendizado de máquina; (v) transformar a nuvem de pousos em risco
e janela de lançamento. **Objetivo específico.** Uma previsão diária, aberta e reproduzível para lançamentos do campus
Darcy Ribeiro da UnB, com regiões de 50% e 90% que acertam na proporção anunciada.

**ODS.** *ODS 9 (Indústria, inovação e infraestrutura)*: plataformas de quase-espaço baratas para testar cargas e
subsistemas de satélite. *ODS 4 (Educação de qualidade)*: lançamentos educacionais mais seguros com escolas do DF.
*ODS 11 (Cidades sustentáveis)*: reduzir o risco de queda em áreas habitadas e perto de aeródromos.
*ODS 13 (Ação climática)*: radiossondagens alimentam previsão do tempo e reanálises; recuperar sondas reduz lixo eletrônico.

# Revisão da literatura

O planejamento de missões com balões meteorológicos combina um modelo de voo (subida a taxa quase constante, estouro,
descida com velocidade que depende da densidade do ar) com perfis de vento de previsão. @sobester2013 descrevem esse
planejamento e @sobester2014 propõem o modelo Monte Carlo do ASTRA, que trata a altitude de estouro e o vento como
incertos e produz uma nuvem de pontos de pouso em vez de um ponto. O StratoBSB segue a mesma ideia e acrescenta o
que faltava: **medir a cobertura real** dessa nuvem em voos observados, como pede a literatura de previsão
probabilística [@gneiting2007].

A deriva de radiossondas é bem documentada. @seidel2011 estimaram, a partir de dados globais, que a deriva horizontal
na subida chega a dezenas de quilômetros e varia com a latitude e a estação; @voggenberger2024 reconstruíram
posições de radiossondas a partir do vento medido, mostrando que ignorar a deriva gera erros sistemáticos. Esses
trabalhos inspiraram o uso do arquivo IGRA [@durre2018] como fonte de milhares de perfis de vento observados.

A qualidade do vento do modelo é o limite do método. @dharmalingam2019 avaliaram previsões de trajetória de balões na
baixa estratosfera e encontraram erros que crescem rapidamente com a antecedência; @cadiou2026 mostraram, com os balões
do Stratéole 2, erros persistentes nos ventos do ERA5 [@hersbach2020] nos trópicos. A correção estatística da saída de
modelos numéricos (*Model Output Statistics*) é clássica em meteorologia [@glahn1972] e é a forma de aprendizado de
máquina usada aqui. A lógica de "ambiente atmosférico + Monte Carlo" também está no RocketPy [@ceotto2021], que
inspirou o projeto.

**Lacuna.** Não há validação aberta e em larga escala de preditores de pouso com voos brasileiros, nem uma
ferramenta que una incerteza calibrada, correção do vento com radiossondas locais e uma camada SIG de risco.

# Metodologia

```{{mermaid}}
flowchart LR
  A[SondeHub<br>telemetria GNSS] --> D[ETL e limpeza<br>voos.py]
  B[IGRA<br>9 mil sondagens] --> E[Base de vento<br>observado × modelo]
  C[GFS / ERA5<br>Zarr, GRIB2] --> F[Campo de vento<br>CampoVento]
  D --> G[Simulador RK4<br>+ Monte Carlo]
  F --> G
  E --> H[ML: correção<br>do vento MOS]
  G --> I[Validação<br>e calibração]
  G --> J[Climatologia<br>2015–2025]
  J --> K[SIG H3: risco<br>e recuperação]
  G --> L[Previsão diária<br>GitHub Actions]
```

## Descrição dos dados

| Fonte | O que é | Formato e acesso | Período | Uso no projeto |
|---|---|---|---|---|
| SondeHub [@sondehub] | telemetria GNSS de radiossondas (posição, altitude a cada 1 s) | JSON via API | {c['sh_periodo']} ({c['sh_n']} voos; {dfv['voos_validados']} de Brasília com pouso confiável) | validação do simulador; vento medido pela sonda |
| IGRA v2 [@igra; @durre2018] | perfis oficiais de vento, pressão, altura e temperatura da estação 83378 (Brasília) | texto de largura fixa (NOAA/NCEI) | 2013–2026, {_mil(c['igra_n'])} sondagens | alvo do ML; erro do vento por camada |
| ERA5 [@hersbach2020] | reanálise horária 0,25°, 37 níveis de pressão | **Zarr** ARCO na nuvem do Google [@arcoera5], leitura de *chunks* | {anos[0]}–2026, 12 UTC | climatologia; ML |
| GFS [@gfs] | análise e previsões 0,25° (NOAA) | **GRIB2** na AWS, só os bytes necessários (`.idx` + *range*) | análise nov–dez/2026; previsões 24–120 h; 48 h de 2025–2026 | validação, previsão diária, ML |
| ESA WorldCover [@zanaga2022] | cobertura do solo 10 m (Sentinel-1/2) | **COG** na AWS, leitura por janela e *overview* | 2021 | exposição e recuperação |
| Copernicus DEM GLO-30 [@copdem] | modelo digital de superfície 30 m | **COG** na AWS | — | declividade |
| Kontur Population [@kontur2023] | população em hexágonos H3 (400 m) | GeoPackage | 2023 | exposição |
| OurAirports [@ourairports] | aeródromos | CSV | 2026 | raio de 5 km em UTM |
| NOAA CPC [@qbo] | índice da Oscilação Quase-Bienal (30 hPa) | texto | 1979–2026 | série temporal |

Tudo é público. Nenhuma chave de API é necessária; o código não guarda credenciais. Os resultados derivados
(GeoParquet dos hexágonos, tabelas de validação, métricas) estão no repositório em `results/`.

## Processo de ETL e engenharia de dados

*Coleta.* Cada fonte tem uma função de download idempotente em `dados.py`/`igra.py`/`risco.py` (não baixa de novo o que
já existe — cache de intermediários, como ensinado na aula do pipeline geoespacial). Do ERA5 lê-se só o *chunk* do horário;
do GFS, só as mensagens GRIB de u, v e altura geopotencial; dos COG, só a janela da área de estudo em resolução reduzida.

*Limpeza da telemetria (SondeHub).* Remoção de quadros duplicados (vários receptores), de quadros com menos de 4
satélites e de saltos fisicamente impossíveis (> 150 m/s na horizontal ou > 60 m/s na vertical); recorte do período em
solo antes do lançamento e depois do pouso. Na validação nacional entram só voos recebidos **desde o lançamento**
(altitude inicial a menos de 600 m do terreno do GFS), com estouro acima de 15 km e descida acompanhada até menos de 8 km.

*Engenharia de variáveis.* Taxa de subida (regressão linear da altitude), altitude de estouro, velocidade de descida
ao nível do mar w₀ (regressões por faixa de 1 km corrigidas pela densidade), vento medido pela sonda (derivada da posição
GNSS em janelas de 60 s, uma amostra a cada 250 m). No IGRA, altura de todos os níveis por interpolação em ln p entre os
níveis padrão e conversão de direção/velocidade para u e v; controle de qualidade descarta resíduos > 30 m/s.

## Modelo físico e Monte Carlo

Subida a taxa constante até a altitude de estouro; descida com $w(h) = w_0\\sqrt{{\\rho_0/\\rho(h)}}$ (atmosfera padrão);
deslocamento horizontal $\\dot\\lambda = u/[(R+h)\\cos\\varphi]$, $\\dot\\varphi = v/(R+h)$, com o vento interpolado
(bilinear na horizontal, linear na altura geopotencial) e integração Runge-Kutta de 4ª ordem com passo de 10 s.
O Monte Carlo sorteia taxa de subida, altitude de estouro e w₀ e soma a cada trajetória uma perturbação constante de vento
com desvio-padrão σ. **σ não é chutado: é calibrado** para que 50% e 90% dos pousos reais caiam dentro das regiões
de 50% e 90%.

## Modelo de aprendizado de máquina: correção do vento (MOS)

*Por que ML.* O simulador herda o erro do vento do modelo, que tem uma parte sistemática (viés por altitude, por estação,
ligada ao cisalhamento) que um modelo estatístico pode aprender a partir de observações — a abordagem *MOS* [@glahn1972].
É um problema de **regressão tabular** com dezenas de milhares de amostras e ~12 variáveis: modelos de árvores e lineares
são adequados; deep learning não se justifica (pouca estrutura espacial, poucos dados por variável), por isso entra só
uma MLP pequena como comparação.

*Alvo.* Resíduo *r* = vento observado pela radiossonda − vento do modelo, componentes u e v, em cada nível da sondagem.
*Variáveis.* ln p; u, v e velocidade do modelo no nível; u e v do modelo um "degrau" acima e abaixo (contexto vertical);
cisalhamento ∂u/∂ln p e ∂v/∂ln p; mês em seno/cosseno.
*Fontes.* (a) **GFS com 48 h de antecedência** — o caso operacional ({_mil(ml_g.get('sondagens_treino', 0))} sondagens de treino em 2025,
{ml_g.get('sondagens_teste', '—')} de teste em 2026); (b) **ERA5** — o caso da climatologia ({_mil(ml_e.get('sondagens_treino', 0))} sondagens de treino
2015–2024, {ml_e.get('sondagens_teste', '—')} de teste 2025–2026).
*Baselines.* (0) modelo sem correção; (1) viés médio por faixa de pressão.
*Modelos.* Ridge (com padronização), Random Forest, Gradient Boosting (HistGradientBoosting) e MLP (64-32, ReLU, Adam,
*early stopping*), todos do scikit-learn, um regressor por componente.

## Treinamento e hiperparâmetros

Divisão **temporal** (nada do futuro no treino). Os hiperparâmetros foram escolhidos por busca em grade com validação
cruzada temporal; depois o modelo foi **re-treinado com todo o treino** e avaliado **uma única vez** no teste
(protocolo das aulas de ML). A escolha do modelo final usa o RMSE da validação cruzada, não o do teste.

**GFS 48 h:**

{tab_hp(ml_g)}

**ERA5:**

{tab_hp(ml_e)}

## Validação cruzada

Validação cruzada **temporal em blocos**, do tipo *forward chaining*: em cada dobra treina-se com os blocos anteriores e
valida-se no bloco seguinte (trimestres de 2025 para o GFS; os quatro últimos anos do treino para o ERA5). Embaralhar
níveis de uma mesma sondagem entre treino e validação vazaria informação, porque níveis vizinhos são correlacionados;
por isso os blocos são de tempo inteiro. Na validação do simulador não há ajuste de parâmetros ao alvo: cada voo é
simulado com os próprios parâmetros medidos (taxa de subida, estouro, w₀), e a única grandeza calibrada (σ) é reportada
por região e por antecedência.

## Métricas de avaliação

Para trajetórias: **erro do ponto de pouso** (distância geodésica WGS84, km) e **erro relativo** (erro / deriva).
Para a incerteza: **cobertura** (fração de pousos reais dentro das regiões de 50% e 90%, medida pela distância de
Mahalanobis à nuvem Monte Carlo). Para o ML: **RMSE vetorial** do vento (m/s), MAE por componente, R² do resíduo e o erro da
deriva na subida (km) obtido integrando o vento corrigido. Comparação sempre contra baselines.

# Resultados

## Validação do simulador em Brasília

{_tab_df(dfv)}

![{dfv['voos_validados']} radiossondas de Brasília: trajetória observada (cinza) e simulada (laranja)](figuras/validacao_mapa.png){{width=75%}}

![Erro de pouso por método](figuras/validacao_erros.png)

O simulador com o vento GFS completo erra {br(dfv['simulador_gfs']['mediana_km'])} km (mediana), {ganho_df:.0f}% menos que a persistência.
Cortar o vento em 50 hPa piora o resultado — a estratosfera importa — e usar o vento **médio do mês** em vez do vento do dia
multiplica o erro por cinco: a pergunta do professor Emanuel (vento diário × mensal) tem resposta quantitativa.

## Validação em escala nacional

| Região | Voos | Deriva mediana (km) | Erro mediano (km) | Erro P90 (km) |
|---|---|---|---|---|
{linhas_reg}
| **Total** | **{brv['voos_validados']}** | **{br(brv['deriva_obs_mediana_km'], 0)}** | **{br(brv['simulador_gfs']['mediana_km'])}** | **{br(brv['simulador_gfs']['p90_km'])}** |

![Erro × deriva e erro por região (hindcast com a análise GFS)](figuras/validacao_brasil.png)

O erro não cresce na proporção da deriva: no Sul, onde os balões andam mais de 100 km, o erro continua perto de 10 km
(erro relativo mediano de {br(brv['erro_relativo_mediano'] * 100, 0)}% no conjunto). A persistência por sítio erra
{br(brv['persistencia_por_sitio']['mediana_km'])} km.

## Calibração da incerteza

![Cobertura das regiões de 50% e 90% em função do ruído de vento σ](figuras/calibracao.png){{width=70%}}

Com σ = 1 m/s, {br(c1.get('cobertura50', 0) * 100, 0)}% dos voos caem na região de 50% e {br(c1.get('cobertura90', 0) * 100, 0)}% na de 90%;
com σ = 2 m/s as regiões ficam largas demais ({br(c2.get('cobertura50', 0) * 100, 0)}% e {br(c2.get('cobertura90', 0) * 100, 0)}%).
O valor que leva a região de 90% ao nominal é σ ≈ {br(brv.get('ruido_para_cobertura90_nominal_ms'))} m/s (vento de análise).

## Erro em função da antecedência

| Antecedência | Voos | Erro mediano (km) | Erro P90 (km) | σ calibrado (m/s) |
|---|---|---|---|---|
{linhas_lead}

![Erro de pouso com previsões GFS de 1 a 5 dias](figuras/antecedencia.png)

Este é o cenário real: a equipe decide o lançamento dias antes. A previsão diária do site usa o σ da tabela acima
para cada antecedência, então a elipse de amanhã é mais estreita que a de daqui a 3 dias — e ambas são honestas.

## Onde o vento do modelo erra

![RMSE do vento por altitude: GFS análise × SondeHub, GFS 48 h e ERA5 × IGRA](figuras/vento_camadas.png){{width=70%}}

O erro é maior na corrente de jato (12–17 km) e acima de 24 km, onde há menos observações assimiladas. Na
média nacional o RMSE vetorial da análise GFS contra o vento medido pelas sondas é {br(brv.get('vento_gfs_rmse_vetorial_global_ms'))} m/s.

## Aprendizado de máquina

**GFS 48 h, teste em 2026:**

{tab_ml(ml_g)}

**ERA5, teste em 2025–2026:**

{tab_ml(ml_e)}

![Comparação dos modelos de correção do vento](figuras/ml_modelos.png)

Resultado honesto: a correção reduz pouco o erro. No GFS 48 h, {deriva_ml(ml_g)}. As variáveis mais importantes
(permutação) são {imp} — o próprio vento do modelo e seu contexto vertical; mês e altitude quase não ajudam.
**Conclusão:** o erro do vento é dominado por uma componente não previsível a partir do perfil do modelo; o caminho certo
é tratá-lo como **incerteza calibrada** (Monte Carlo com σ por antecedência), e não como viés a corrigir. O intervalo
quantílico de 80% do Gradient Boosting cobriu {br(ml_g.get('incerteza_quantilica', {}).get('u', {}).get('cobertura_intervalo_80', 0) * 100, 0)}%
dos casos de teste (u) — abaixo do nominal, sinal de mudança de regime entre 2025 e 2026 (*data drift*).

## Climatologia {anos[0]}–{anos[1]} e série temporal

![Densidade de pousos por mês (vento diário ERA5)](figuras/climatologia_mensal.png)

Em {nomes_mes[mes_max]} a distância mediana de pouso é a maior do ano, {br(jun.get('distancia_mediana_km'), 0)} km (rumo {br(jun.get('direcao_media_graus'), 0)}°); em {nomes_mes[mes_min]},
a menor, {br(out.get('distancia_mediana_km'), 0)} km. No verão o balão cai a oeste; no inverno, a leste — reflexo dos ventos de oeste
da alta troposfera no inverno e dos ventos de leste da estratosfera no verão.

![Vento médio sobre o local de lançamento por mês e altitude](figuras/perfil_vento.png)

![Série temporal da deriva e a Oscilação Quase-Bienal](figuras/serie_qbo.png)

A deriva de um mesmo mês muda de um ano para outro. Parte dessa variação acompanha a Oscilação Quase-Bienal [@baldwin2001]
(correlação de {br(corr_qbo, 2)} entre a anomalia leste–oeste e o índice QBO em 30 hPa): em anos de QBO de leste a
estratosfera empurra o balão mais para oeste. Por isso uma climatologia de um único ano não basta.

![O vento médio mensal subestima a dispersão real](figuras/diario_vs_mensal.png){{width=75%}}

## Risco e janela de lançamento (SIG)

Os pousos simulados foram agregados em hexágonos H3 de resolução 7 [@h3] e cruzados com cobertura do solo, relevo,
população e aeródromos (buffer de 5 km calculado em SIRGAS 2000 / UTM 23S). Por mês, calcula-se a probabilidade de o
balão cair em área habitada (>100 hab/km²), a até 5 km de um aeródromo e em água, e um índice de recuperação
(terreno aberto e plano).

![Risco e recuperação por mês](figuras/risco_mensal.png)

No ano, {br(ris.get('ano', {}).get('p_area_habitada_pct'))}% dos pousos caem em área habitada,
{br(ris.get('ano', {}).get('p_ate5km_aerodromo_pct'))}% a até 5 km de um aeródromo e {br(ris.get('ano', {}).get('p_agua_pct'))}% em água.
Os meses com menor risco e melhor recuperação são **{meses_rec}**. O mapa interativo está em [Mapas](mapas.qmd).

O local de lançamento (Instituto de Física, campus Darcy Ribeiro) fica dentro do Plano Piloto, a cerca de 13 km do
Aeroporto de Brasília e às margens do Lago Paranoá: por isso a parcela de pousos perto de aeródromos e em área habitada
não é desprezível, e a escolha do dia pela previsão importa. O sítio é um parâmetro (`SITIOS` em `climatologia.py`):
a mesma análise roda para qualquer outro ponto de lançamento.

# Deploy

Código no GitHub e site no **GitHub Pages**, publicado por GitHub Actions: `ci.yml` roda lint (ruff) e testes (pytest) a
cada *push*; `previsao.yml` roda **todo dia às 07h13 de Brasília**, baixa o ciclo GFS mais recente da NOAA, simula 300
lançamentos para cada um dos próximos 3 dias, renderiza o site com Quarto e publica — dado atualizado automaticamente, sem
servidor.

# Código e reprodutibilidade

Ambiente com `uv` (`pyproject.toml` + `uv.lock`). Para reproduzir tudo do zero:

```bash
git clone {REPO} && cd strato-bsb
uv sync
uv run python -m strato_bsb.pipeline   # baixa os dados, valida, treina, gera figuras e o site
uv run quarto render relatorio         # site em site/
```

Os módulos estão em `src/strato_bsb/` (dados, voos, fisica, ventos, validacao, validacao_brasil, igra, ml, climatologia,
risco, previsao, graficos, site). Detalhes em [Dados e código](dados.qmd).

# Produto final

1. **Previsão diária** de pouso para lançamentos da UnB (campus Darcy Ribeiro) com regiões de 50/90% calibradas e indicadores de risco ([página](previsao.qmd)).
2. **Mapas web**: validação nacional, climatologia mensal e hexágonos H3 de risco ([página](mapas.qmd)).
3. **Base de dados aberta** de voos validados, vento sonda × modelo e risco em H3 (GeoParquet, consultável com DuckDB).
4. **Pacote Python** reprodutível, com testes e integração contínua.

# Limitações e próximos passos

- O histórico completo do SondeHub (S3) ficou fechado ao público; a validação com GNSS usa os voos dos últimos ~10 dias
  ({brv['voos_validados']} voos, 12 sítios) e os perfis de vento do IGRA compensam no volume. Um próximo passo é pedir acesso ao
  histórico e repetir a validação com milhares de voos.
- O ERA5 assimila as mesmas radiossondas usadas no ML; o caso do GFS 48 h é o teste independente.
- Os parâmetros do balão do Distrito Espacial (taxa de subida, estouro) são hipóteses; o código aceita os valores reais
  assim que houver voos da equipe — cada voo novo também vira dado de validação.
- O índice de risco é simples e auditável, não uma análise de segurança. Lançamentos exigem autorização do DECEA.
- Próximos passos: previsão por conjunto (GEFS) no lugar do ruído gaussiano; publicar a base no Hugging Face/Zenodo.

# Conclusão

Com física simples e vento de previsão aberto é possível prever o pouso de um balão estratosférico com erro de
~{br(brv['simulador_gfs']['mediana_km'], 0)} km — e, mais importante, **dizer quanto se pode confiar** nessa previsão, com regiões
calibradas contra voos reais. O aprendizado de máquina mostrou onde está o limite (o erro aleatório do vento), e a
camada SIG transforma a previsão em decisão: onde e quando lançar.

# Referências {{.unnumbered}}

::: {{#refs}}
:::
"""


def _tab_df(dfv):
    g, p50, mm, pe = (dfv["simulador_gfs"], dfv["simulador_gfs_vento_ate_50hPa"], dfv["vento_medio_mensal_era5"],
                      dfv["persistencia_deriva_media"])
    return f"""| Método | Erro mediano (km) | Erro médio (km) | P90 (km) |
|---|---|---|---|
| **Simulador, vento GFS completo** | **{br(g['mediana_km'])}** | {br(g['media_km'])} | {br(g['p90_km'])} |
| Simulador, vento só até 50 hPa | {br(p50['mediana_km'])} | {br(p50['media_km'])} | {br(p50['p90_km'])} |
| Persistência (deriva média dos outros voos) | {br(pe['mediana_km'])} | {br(pe['media_km'])} | {br(pe['p90_km'])} |
| Simulador, vento médio mensal ERA5 | {br(mm['mediana_km'])} | {br(mm['media_km'])} | {br(mm['p90_km'])} |

Deriva observada mediana: {br(dfv['deriva_observada_mediana_km'])} km."""


def pagina_mapas():
    return """---
title: "Mapas interativos"
toc: false
---

## Previsão e climatologia (Brasília)

Pousos prováveis por mês (ERA5), validação com radiossondas de Brasília e o raio de 5 km do Aeroporto de Brasília.

<iframe class="mapa" src="mapas/mapa.html"></iframe>

## Risco e recuperação em hexágonos H3

Probabilidade de pouso, índice de risco (pouso × exposição) e índice de recuperação por hexágono (~5 km²),
com os aeródromos da região. Passe o mouse para ver os valores.

<iframe class="mapa" src="mapas/mapa_risco_h3.html"></iframe>

## Validação nacional

Trajetórias observadas (cinza) e simuladas (laranja) de radiossondas da América do Sul, e os pontos finais.

<iframe class="mapa" src="mapas/mapa_brasil.html"></iframe>
"""


def pagina_dados(c):
    return f"""---
title: "Dados e código"
---

## Reproduzir

```bash
git clone {REPO} && cd strato-bsb
uv sync                                   # ambiente (Python 3.12)
uv run python -m strato_bsb.pipeline      # tudo: dados → validação → ML → climatologia → risco → figuras
uv run quarto render relatorio            # site estático em site/
uv run pytest -q                          # testes da física
```

Etapas isoladas: `python -m strato_bsb.dados gfs`, `python -m strato_bsb.igra`, `python -m strato_bsb.validacao`,
`python -m strato_bsb.validacao_brasil`, `python -m strato_bsb.ml gfs`, `python -m strato_bsb.climatologia multianual`,
`python -m strato_bsb.risco camadas`, `python -m strato_bsb.previsao`.

## Arquivos de resultado (no repositório)

| Arquivo | Conteúdo |
|---|---|
| `results/validacao/validacao_voos.csv` | 19 voos de Brasília: pouso observado, simulado e erros por método |
| `results/validacao/erro_antecedencia.csv` | erro por voo e antecedência (0–120 h) e confiança Monte Carlo |
| `results/validacao_brasil/validacao_voos.csv` | {c['br']['voos_validados']} voos da América do Sul: sítio, região, deriva, erro |
| `results/validacao_brasil/vento_sonda_vs_gfs.parquet` | vento medido pela sonda × GFS (u, v, altitude) |
| `results/ml/*/metricas.json` | métricas, hiperparâmetros, importância das variáveis |
| `results/climatologia/serie_deriva_mensal.csv` | deriva média por mês e ano + índice QBO |
| `results/risco/risco_h3.parquet` | **GeoParquet** dos hexágonos H3 com probabilidade, exposição, risco e recuperação |
| `results/previsao/ultima.json` | previsão mais recente (atualizada pelo GitHub Actions) |

## Consulta com DuckDB (GeoParquet)

```python
import duckdb
duckdb.sql(\"\"\"
  SELECT h3, round(p_ano*100, 2) AS p_pouso_pct, round(frac_urbano, 2) AS urbano,
         round(populacao) AS hab, perto_aerodromo, round(risco, 3) AS risco
  FROM 'results/risco/risco_h3.parquet' ORDER BY risco DESC LIMIT 10\"\"\")
```

## Dicionário rápido

- **deriva**: distância entre o lançamento e o pouso (km).
- **erro de pouso**: distância entre o pouso previsto e o observado (km).
- **σ (ruído de vento)**: desvio-padrão da perturbação de vento do Monte Carlo, calibrado com voos reais.
- **cobertura**: fração de voos reais dentro da região de 50% ou 90% prevista.
- **MOS**: correção estatística da saída de um modelo numérico com observações.
"""


def pagina_previsao():
    j = _ler("results/previsao/ultima.json")
    if not j:
        return "---\ntitle: \"Previsão\"\n---\n\nAinda não há previsão gerada.\n"
    ger = dt.datetime.fromisoformat(j["gerado_em_utc"]).strftime("%d/%m/%Y %H:%M UTC")
    linhas = []
    for prev in j["previsoes"]:
        t = dt.datetime.fromisoformat(prev["lancamento_utc"].replace("Z", "")) - dt.timedelta(hours=3)
        r = prev.get("risco") or {}
        linhas.append(f"| {t:%d/%m} às {t:%H}h | {prev['horas_previsao']} h | {br(prev['distancia_mediana_km'], 0)} km | "
                      f"{prev['direcao_media_graus']:.0f}° | {br(prev.get('ruido_vento_ms'))} m/s | "
                      f"{br(r.get('p_area_habitada_pct'))}% | {br(r.get('p_ate5km_aerodromo_pct'))}% | {br(r.get('recuperacao_media'), 2)} |")
    tab = "\n".join(linhas)
    return f"""---
title: "Previsão de pouso — lançamentos da UnB (campus Darcy Ribeiro)"
toc: false
---

**Ciclo GFS:** {j['previsoes'][0]['ciclo_gfs'][:16].replace('T', ' ')} UTC · **gerado em:** {ger} ·
300 simulações por lançamento · atualizado todo dia às 07h13 (Brasília) pelo GitHub Actions.

| Lançamento | Antecedência | Distância mediana | Rumo do pouso | σ calibrado | Área habitada | ≤ 5 km de aeródromo | Recuperação |
|---|---|---|---|---|---|---|---|
{tab}

<iframe class="mapa" src="mapas/previsao_mapa.html"></iframe>

Elipse cheia: 50% dos pousos; contorno externo: 90%. O ruído de vento σ cresce com a antecedência, como medido na
[validação](relatorio.qmd#erro-em-função-da-antecedência). Balão assumido: subida {br(j['balao']['subida_media'])} ± {br(j['balao']['subida_dp'])} m/s,
estouro {br(j["balao"]["estouro_medio"] / 1000, 0)} ± {br(j["balao"]["estouro_dp"] / 1000)} km, descida {br(j['balao']['w0_medio'])} m/s ao nível do mar.

::: {{.callout-warning}}
{AVISO}
:::
"""


# ----------------------------------------------------------------------------- mapa da previsão
def gerar_previsao():
    import folium

    p = RAIZ / "results" / "previsao" / "ultima.json"
    if not p.exists():
        return
    j = json.loads(p.read_text())
    s = j["sitio"]
    mp = folium.Map(location=[s["lat"] + 0.1, s["lon"] + 0.1], zoom_start=10, tiles="OpenStreetMap", control_scale=True)
    cores = ["#1B3A6B", "#E07A1F", "#2E7D5B"]
    for k, prev in enumerate(j["previsoes"]):
        c = cores[k % 3]
        t = dt.datetime.fromisoformat(prev["lancamento_utc"].replace("Z", ""))
        local = (t - dt.timedelta(hours=3)).strftime("%d/%m às %Hh")
        fg = folium.FeatureGroup(name=f"Lançamento {local} (Brasília)", show=True)
        folium.Polygon([[b, a] for a, b in prev["elipse90"]], color=c, weight=1, fill=True, fill_opacity=0.08,
                       tooltip=f"{local}: 90% dos pousos").add_to(fg)
        folium.Polygon([[b, a] for a, b in prev["elipse50"]], color=c, weight=2, fill=True, fill_opacity=0.2,
                       tooltip=f"{local}: 50% dos pousos").add_to(fg)
        for a, b in prev["pousos_amostra"][::3]:
            folium.CircleMarker([b, a], radius=1.5, color=c, fill=True, opacity=0.6).add_to(fg)
        fg.add_to(mp)
    folium.Marker([s["lat"], s["lon"]], tooltip="Lançamento: UnB — campus Darcy Ribeiro", icon=folium.Icon(color="darkblue", icon="star")).add_to(mp)
    folium.Circle([-15.8711, -47.9186], radius=5000, color="#B23A3A", fill=True, fill_opacity=0.08, tooltip="SBBR (5 km)").add_to(mp)
    folium.LayerControl(collapsed=False).add_to(mp)
    (REL / "mapas").mkdir(parents=True, exist_ok=True)
    mp.save(REL / "mapas" / "previsao_mapa.html")
    (REL / "previsao.qmd").write_text(pagina_previsao(), encoding="utf-8")


# ----------------------------------------------------------------------------- montagem
def contexto() -> dict:
    c = {
        "df": _ler("results/validacao/metricas.json"),
        "br": _ler("results/validacao_brasil/metricas.json"),
        "lead": _ler("results/validacao/antecedencia.json"),
        "ml_gfs": _ler("results/ml/gfs/metricas.json"),
        "ml_era5": _ler("results/ml/era5/metricas.json"),
        "clim": _clim(),
        "risco": _ler("results/risco/indicadores.json"),
    }
    c["igra_n"] = _ler("results/igra_resumo.json", {"sondagens": 0})["sondagens"]
    a = c["clim"].get("anos", [2025, 2025])
    c["clim_anos"] = a[1] - a[0] + 1
    c["clim_n"] = c["clim"].get("n_pousos", 0) or 0
    resumo = RAIZ / "results" / "validacao_brasil" / "resumo_dados.json"
    if resumo.exists():
        r = json.loads(resumo.read_text())
        c["sh_n"], c["sh_periodo"] = r["voos_baixados"], r["periodo"]
    else:
        c["sh_n"], c["sh_periodo"] = "—", "—"
    return c


def gerar():
    REL.mkdir(exist_ok=True)
    (REL / "_quarto.yml").write_text(QUARTO_YML, encoding="utf-8")
    (REL / "estilo.css").write_text(ESTILO, encoding="utf-8")
    (REL / "figuras").mkdir(exist_ok=True)
    for f in (RAIZ / "results" / "figuras").glob("*.png"):
        shutil.copy(f, REL / "figuras" / f.name)
    c = contexto()
    (REL / "index.qmd").write_text(pagina_inicio(c), encoding="utf-8")
    (REL / "relatorio.qmd").write_text(pagina_relatorio(c), encoding="utf-8")
    (REL / "mapas.qmd").write_text(pagina_mapas(), encoding="utf-8")
    (REL / "dados.qmd").write_text(pagina_dados(c), encoding="utf-8")
    gerar_previsao()


if __name__ == "__main__":
    gerar()
