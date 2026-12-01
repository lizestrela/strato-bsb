# StratoBSB — onde o balão estratosférico vai cair?

**Previsão de trajetória e de zonas de pouso de balões estratosféricos no Distrito Federal**, com um simulador físico de voo alimentado por ventos de reanálise (ERA5/Copernicus) e de previsão (GFS/NOAA), validado com voos reais de radiossondas lançadas do Aeroporto de Brasília (rede SondeHub).

Projeto final (capstone) do **Future Tech Leaders Brasil 2026 — Space Tech Bootcamp** (PNUD, AEB) · Liz Stella Cunha Bernardes Monteiro · Engenharia Aeroespacial, UnB · Distrito Espacial (LASE/UnB + AEB).

- **Site (storytelling, mapas e previsão diária):** https://lizestrela.github.io/strato-bsb/
- **Slides da apresentação:** https://lizestrela.github.io/strato-bsb/slides/ · `apresentacao/StratoBSB_apresentacao.pptx`

![Validação](results/figuras/validacao_mapa.png)

## O que o projeto entrega

1. **Simulador físico** (`src/strato_bsb/fisica.py`): subida a taxa constante, estouro, descida `w(h) = w0·sqrt(ρ0/ρ(h))`, deriva horizontal com o vento interpolado em latitude, longitude e altitude; integração Runge-Kutta 4 (passo de 10 s), vetorizada para Monte Carlo.
2. **Validação com voos reais** (`validacao.py`): pouso previsto × pouso observado de radiossondas de Brasília, com o vento da análise GFS mais próxima. Compara com três alternativas: vento cortado em 50 hPa, vento médio mensal (ERA5) e persistência.
3. **Mapas mensais de pouso** (`climatologia.py`): Monte Carlo para cada dia de 2025 (ERA5, 12 UTC) a partir da UnB/FCTE Gama; distância, direção, probabilidade por setor e raio de dispersão; comparação **vento diário × vento médio mensal**.
4. **Previsão operacional automática** (`previsao.py` + `.github/workflows/previsao.yml`): todo dia o GitHub Actions baixa a previsão GFS mais recente, simula lançamentos da FCTE para os próximos 3 dias e republica o site.
5. **Site estático** (`site/`) publicado pelo GitHub Pages; testes e lint no CI (`.github/workflows/ci.yml`).

Os números atualizados estão em `results/validacao/metricas.json` e `results/climatologia/climatologia_FCTE_Gama_2025.json`.

## Como reproduzir

Requisitos: [uv](https://docs.astral.sh/uv/) (instala o Python e as dependências). Nenhuma chave de API é necessária.

```bash
git clone https://github.com/lizestrela/strato-bsb && cd strato-bsb
uv sync
uv run python -m strato_bsb.dados sondehub     # voos recentes de Brasília (API SondeHub)
uv run python -m strato_bsb.dados gfs          # análises GFS (NOAA, AWS Open Data) para a validação
uv run python -m strato_bsb.dados era5 2025    # vento ERA5 diário às 12 UTC (ARCO-ERA5, Google Cloud)
uv run python -m strato_bsb.voos               # limpeza e segmentação dos voos
uv run python -m strato_bsb.validacao          # hindcast e métricas
uv run python -m strato_bsb.climatologia       # mapas mensais (Monte Carlo)
uv run python -m strato_bsb.previsao           # previsão dos próximos 3 dias
uv run python -m strato_bsb.graficos           # figuras e mapa interativo
uv run python -m strato_bsb.site               # gera o site em site/
uv run pytest -q                               # testes da física
```

Os dados brutos ficam em `data/` (fora do Git). O download do ERA5 lê só os blocos necessários do Zarr na nuvem e recorta a região do DF.

## Manutenção

- A previsão diária roda sozinha (`previsao.yml`, 07:13 de Brasília) e pode ser disparada à mão em *Actions → previsao → Run workflow*.
- Parâmetros do sítio e do balão: `SITIOS` e `BALAO` em `src/strato_bsb/climatologia.py` (ajuste com os dados reais do balão do Distrito Espacial).
- Para atualizar a validação com voos mais recentes, rode de novo `dados sondehub`, `dados gfs`, `voos` e `validacao`.

## Limitações

- A API pública do SondeHub oferece apenas os voos dos últimos dias (o arquivo histórico deixou de aceitar acesso anônimo), então a validação cobre uma semana de voos.
- Altitude dos níveis do ERA5 pela atmosfera padrão; terreno com altitude constante (~1.050 m); parâmetros do balão educacional assumidos.
- Radiossondas e o balão do Distrito Espacial têm massa, balão e paraquedas diferentes.

> **Aviso:** ferramenta acadêmica de planejamento. Não substitui as autorizações e coordenações exigidas pelo DECEA para lançamento de balões livres não tripulados nem a análise de segurança da missão.

## Licenças e atribuições

Código sob licença MIT. Contém dados modificados do Copernicus Climate Change Service (ERA5). Telemetria de radiossondas da rede SondeHub sob CC BY-SA 2.0 (os resultados derivados publicados aqui herdam CC BY-SA). GFS: NOAA (domínio público). Mapas base © OpenStreetMap contributors.
