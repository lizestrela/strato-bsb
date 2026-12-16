# Perguntas prováveis da banca, com respostas

Organizadas pelos 6 critérios de avaliação (0–10 cada). Números da versão revisada (01/12/2026), em `results/`.

## 1. Novidade e originalidade

**Já existem preditores de balão (Tawhiri/SondeHub, ASTRA). O que o seu tem de diferente?**
Os preditores públicos dão uma trajetória determinística. O StratoBSB (1) mede o erro em 105 voos reais de 12 sítios e por
antecedência (1 a 5 dias); (2) **calibra** a incerteza: as regiões de 50%/90% foram testadas contra voos reais; (3) usa 9.313
radiossondagens de Brasília para medir e tentar corrigir o erro do vento com ML; (4) transforma a nuvem de pousos em risco
(população, área urbana, aeródromos) e recuperação, por mês, em hexágonos H3. E roda sozinho todo dia.

**Dá para usar em outro lugar?**
Sim: o sítio é um parâmetro, e GFS, ERA5, SondeHub e IGRA são globais. A validação já cobre do Norte ao Sul e Buenos Aires.

## 2. Aspectos técnicos

**Qual é o modelo de ML, exatamente?**
Regressão do resíduo do vento (sonda − modelo), componentes u e v, por nível. Variáveis: ln p, u/v/velocidade do modelo no
nível, u/v um degrau acima e abaixo, cisalhamento e mês (seno/cosseno). Modelos: Ridge, Random Forest, HistGradientBoosting e
MLP, contra dois baselines (sem correção; viés médio por camada). É a abordagem MOS clássica (Glahn & Lowry, 1972).

**Como foi a divisão treino/teste e a validação cruzada?**
Temporal, sem vazamento: GFS 48 h treina em 2025 e testa em 2026; ERA5 treina 2015–2024 e testa 2025–26. Hiperparâmetros por
GridSearch com validação cruzada *forward chaining* em blocos de tempo (trimestres / anos). Depois re-treino com todo o treino
e uma única avaliação no teste. O modelo final é escolhido pelo RMSE da validação cruzada, não do teste.

**O ML melhorou pouco. Isso não é um problema?**
É um resultado. O RMSE do vento GFS 48 h caiu de 5,76 para 5,65 m/s e o erro da deriva na subida de 5,1 para 4,9 km. As variáveis
importantes são o próprio vento do modelo e o contexto vertical; mês e altitude quase não ajudam. Ou seja: o erro restante é
aleatório, e o tratamento certo é incerteza calibrada no Monte Carlo, que é o que a previsão usa. O intervalo quantílico de 80%
cobriu ~70% no teste — sinal de mudança de regime entre 2025 e 2026 (*data drift*), outra razão para não confiar só no ML.

**Por que não deep learning?**
Problema tabular, ~12 variáveis e dezenas de milhares de amostras: árvores e modelos lineares são adequados. A MLP entrou como
comparação e foi a pior no teste.

**Como você sabe que a física está certa?**
Testes automáticos no CI: vento nulo → pousa no lançamento; vento constante → deslocamento = vento × tempo; convergência do passo
de integração; conversões u/v ↔ velocidade/direção; validação cruzada sem vazamento; cobertura do Monte Carlo. E, acima de tudo,
a validação contra 105 voos reais.

**O que é a "calibração" do Monte Carlo?**
Cada simulação recebe um erro de vento sorteado com desvio σ. Para cada voo real calculo em que "nível de confiança" ele caiu
(distância de Mahalanobis à nuvem). Se o modelo é honesto, 50% dos voos caem dentro da região de 50% e 90% na de 90%. Com vento
de análise isso acontece com σ ≈ 1 a 1,5 m/s; com previsão de 5 dias, σ ≈ 2 m/s.

**Por que cortar o vento em 50 hPa piora?**
Porque o balão passa ~15–20% do tempo acima de 20 km, mas é ali que o vento muda de direção (ventos de leste no verão). Em Brasília o erro sobe
de 6,2 para 9,4 km sem a estratosfera.

**E o vento médio mensal que o professor sugeriu?**
Testei: com o vento médio do mês o erro de pouso vai a 32 km (5 vezes mais), porque a média apaga os dias de vento forte e a
variação entre anos (QBO). O vento médio é útil para entender o regime; para prever, precisa do vento do dia. A climatologia usa
o vento de cada dia (ERA5 12 UTC), e não a média.

## 3. Apresentação e domínio

**Qual a principal fonte de erro?**
O vento do modelo, sobretudo na corrente de jato (12–17 km) e acima de 24 km (figura "Onde o vento do modelo erra"), e a
antecedência da previsão. Os parâmetros do balão (taxa de subida, estouro) vêm em segundo lugar.

**Por que o hindcast usa o "último ponto observado" nos voos do Brasil?**
Muitas sondas perdem sinal a alguns km de altitude na descida. Simulo até a mesma altitude do último quadro recebido e comparo ali:
nenhuma extrapolação entra no erro.

## 4. Relação com tecnologias espaciais

GNSS das radiossondas; ESA WorldCover (Sentinel-1/2); Copernicus DEM (TanDEM-X); ERA5 e GFS assimilam dados de satélite; H3; e o
objetivo é dar suporte a missões de quase-espaço do Distrito Espacial (UnB + AEB), plataforma de teste de cargas de satélite.

## 5. Implementação e disponibilização

**Como o site se atualiza?**
`previsao.yml` roda todo dia às 07h13 de Brasília: baixa o ciclo GFS, simula 300 lançamentos para os 3 dias seguintes com σ
calibrado por antecedência, calcula o risco em H3, faz commit do resultado e renderiza o site Quarto no GitHub Pages.
`ci.yml` roda ruff e pytest em cada push. Sem servidor e sem chave de API.

**Dá para reproduzir?**
`uv sync` e `uv run python -m strato_bsb.pipeline`, depois `uv run quarto render relatorio`. Cada etapa também roda isolada.
Resultados derivados (GeoParquet dos hexágonos, tabelas de validação, métricas do ML) estão no repositório.

## 6. Viabilidade

**Isso serve na prática para o Distrito Espacial?**
Sim: a equipe abre o site, vê a elipse de 90% e os indicadores de risco para os próximos 3 dias e escolhe o dia e, pela
climatologia, o mês (maio, julho e agosto têm menor risco e melhor recuperação para lançamentos do campus Darcy Ribeiro). Cada voo da equipe vira dado novo de validação.

**E a regulação?**
A ferramenta não substitui as autorizações do DECEA para balões livres não tripulados; ela ajuda a preparar o pedido (área provável
de pouso) e a análise de risco.

**Limitações?**
Histórico GNSS do SondeHub fechado ao público (10 dias de voos; o IGRA cobre o volume); ERA5 assimila as próprias radiossondas;
parâmetros do balão do Distrito Espacial assumidos; índice de risco simples. Próximos passos: conjunto GEFS, voos próprios,
dataset no Hugging Face/Zenodo.
