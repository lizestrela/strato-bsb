# StratoBSB — onde o balão estratosférico vai cair?

**Previsão probabilística de trajetória e de zona de pouso de balões estratosféricos no Distrito Federal**, com um simulador
físico alimentado por vento de previsão (GFS/NOAA) e de reanálise (ERA5/Copernicus), **validado com voos reais** de radiossonda
(SondeHub), com **incerteza calibrada**, **correção do vento por aprendizado de máquina** treinada com 9 mil radiossondagens de
Brasília (IGRA/NOAA) e uma **camada SIG de risco** em hexágonos H3.

Projeto final do **Future Tech Leaders Brasil 2026 — Space Tech Bootcamp** (PNUD, AEB) · Liz Stella Cunha Bernardes Monteiro ·
Engenharia Aeroespacial, UnB · Distrito Espacial (LASE/UnB + AEB).

- **Site (relatório, previsão diária, mapas):** https://lizestrela.github.io/strato-bsb/
- **Slides:** https://lizestrela.github.io/strato-bsb/slides/ · `apresentacao/StratoBSB_apresentacao.pptx`

![Validação nacional](results/figuras/validacao_brasil.png)

## Principais resultados

| Pergunta | Resultado | Arquivo |
|---|---|---|
| O simulador acerta o pouso? | erro mediano **9,3 km** em 105 voos de 12 sítios (deriva típica 63 km); persistência erra 27,5 km | `results/validacao_brasil/metricas.json` |
| E em Brasília, até o chão? | **6,2 km** em 19 voos; vento médio mensal erra 32 km | `results/validacao/metricas.json` |
| Com dias de antecedência? | 8,0 km (1 dia) → 18,1 km (5 dias) | `results/validacao/antecedencia.json` |
| A incerteza é honesta? | σ = 1–1,5 m/s faz 50%/90% dos voos caírem nas regiões de 50%/90% | idem |
| O ML corrige o vento? | pouco (RMSE 5,76 → 5,65 m/s no GFS 48 h): o erro restante é aleatório → tratado como incerteza | `results/ml/*/metricas.json` |
| Quando lançar do campus Darcy Ribeiro? | 44 mil voos simulados (ERA5 2015–2025): oeste no verão, leste no inverno; maio, julho e agosto com menor risco | `results/climatologia/`, `results/risco/indicadores.json` |

## Como funciona

```
SondeHub (GNSS) ─┐                         ┌─ validação (105 voos) + calibração de σ
IGRA (9 mil)  ───┼─ ETL ─ simulador RK4 ───┼─ ML (MOS): correção do vento
GFS / ERA5    ───┘       + Monte Carlo     ├─ climatologia 2015–2025 → SIG H3 (risco, recuperação)
                                           └─ previsão diária (GitHub Actions) → site Quarto
```

| Módulo (`src/strato_bsb/`) | Faz |
|---|---|
| `dados.py` | downloads: SondeHub (API), GFS (GRIB2 na AWS, só os bytes necessários), ERA5 (Zarr ARCO no Google Cloud) |
| `igra.py` | lê as radiossondagens oficiais de Brasília (IGRA v2, NOAA/NCEI) |
| `voos.py` | limpeza da telemetria (duplicatas, satélites, saltos, pré-lançamento e pós-pouso) e resumo de cada voo |
| `fisica.py` | atmosfera padrão, campo de vento, simulador RK4 vetorizado para Monte Carlo |
| `validacao.py` | hindcast de Brasília (4 métodos) e erro × antecedência (previsões GFS de 24 a 120 h) |
| `validacao_brasil.py` | hindcast nacional, vento da sonda × GFS por camada, calibração da cobertura do Monte Carlo |
| `ml.py` | correção do vento (Ridge, Random Forest, Gradient Boosting, MLP) com validação cruzada temporal |
| `climatologia.py` | Monte Carlo diário 2015–2025 a partir do campus Darcy Ribeiro (sítio configurável em `SITIOS`), série temporal e índice QBO |
| `risco.py` | ESA WorldCover + Copernicus DEM (COG), população Kontur, aeródromos → hexágonos H3, GeoParquet, DuckDB |
| `previsao.py` | previsão dos próximos 3 dias com σ por antecedência e indicadores de risco |
| `graficos.py`, `site.py` | figuras, mapas folium e páginas Quarto (`relatorio/`) |
| `pipeline.py` | roda tudo na ordem, com cache |

## Como reproduzir

Requisitos: [uv](https://docs.astral.sh/uv/). Nenhuma chave de API é necessária.

```bash
git clone https://github.com/lizestrela/strato-bsb && cd strato-bsb
uv sync
uv run python -m strato_bsb.pipeline          # dados → validação → ML → climatologia → risco → figuras → páginas
uv run quarto render relatorio                # site estático em site/ (Quarto vem como dependência de desenvolvimento)
uv run pytest -q                              # testes
```

Só as figuras e o site, a partir dos resultados já versionados: `uv run python -m strato_bsb.pipeline figuras`.
Os dados brutos ficam em `data/` (fora do Git). O pipeline completo leva ~3 h numa máquina de 2 núcleos (a maior parte é o
download do ERA5).

## Automação

- `ci.yml`: ruff + pytest a cada push.
- `previsao.yml`: todo dia às 07:13 de Brasília baixa o GFS, roda a previsão, faz commit e publica o site.
- `pages.yml`: renderiza o Quarto e publica no GitHub Pages quando `relatorio/` ou `results/` mudam.

## Limitações

- O arquivo histórico do SondeHub (S3) deixou de aceitar acesso anônimo; a validação GNSS usa os voos disponíveis na API
  (22/11–01/12/2026). O volume histórico vem do IGRA (perfis de vento, sem posição).
- O ERA5 assimila as mesmas radiossondas; o teste independente do ML é o GFS de 48 h.
- Parâmetros do balão do Distrito Espacial assumidos (`BALAO` em `climatologia.py`); ajuste com os voos reais.
- O índice de risco é simples e auditável, não uma análise de segurança.

> **Aviso:** ferramenta acadêmica de planejamento. Não substitui as autorizações e coordenações exigidas pelo DECEA para
> lançamento de balões livres não tripulados nem a análise de segurança da missão.

## Licenças e atribuições

Código: MIT. ERA5: Copernicus Climate Change Service (dados modificados). Telemetria: SondeHub (CC BY-SA 2.0; resultados
derivados herdam CC BY-SA). IGRA e GFS: NOAA (domínio público). ESA WorldCover 2021 (CC BY 4.0). Copernicus DEM GLO-30
(© DLR/Airbus, licença Copernicus). Kontur Population (CC BY 4.0). OurAirports (domínio público). Mapas © OpenStreetMap.
