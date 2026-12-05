# Roteiro de fala: StratoBSB (6 a 7 minutos)

Ritmo de ~130 palavras por minuto. Os tempos entre colchetes são acumulados. Números da versão revisada de 01/12/2026
(arquivos em `results/`). Slides 12 a 17 são reserva, para perguntas.

---

**Slide 1 — Título** [0:00–0:20]

Boa noite. Eu sou a Liz, estudante de Engenharia Aeroespacial na UnB e parte do Distrito Espacial, o projeto de balões
estratosféricos do LASE com a AEB. Meu projeto final se chama StratoBSB e responde uma pergunta concreta: onde o balão vai
cair — e quanto dá para confiar nessa resposta?

**Slide 2 — Problema e objetivo** [0:20–1:00]

No Distrito Espacial, estudantes e escolas mandam experimentos para a estratosfera. O balão sobe até uns 30 km, estoura e
desce de paraquedas, e em duas ou três horas o vento leva a carga por dezenas de quilômetros. Saber antes onde ela cai decide
a segurança — temos cidades, o Aeroporto de Brasília e dezenas de pistas na região —, a recuperação da carga e o dia do lançamento.

O objetivo foi uma previsão aberta, diária e com incerteza confiável. A pergunta central é: quando eu digo "90% de chance de
cair aqui dentro", isso acontece 90% das vezes?

**Slide 3 — ODS e tecnologias espaciais** [1:00–1:25]

O projeto conversa com o ODS 9, porque balões são o quase-espaço mais barato para testar cargas de satélite; o 4, pela
educação; o 11, porque reduz o risco sobre áreas habitadas e aeródromos; e o 13, porque radiossondas alimentam a previsão do
tempo. E usa tecnologia espacial de ponta a ponta: GNSS das sondas, Sentinel-1 e 2 pelo WorldCover, o DEM do Copernicus e
reanálises que assimilam satélites.

**Slide 4 — Dados** [1:25–2:05]

Tudo aberto e lido direto da nuvem. Cento e cinco voos reais de radiossonda de doze sítios da América do Sul, com GPS a cada
segundo, do SondeHub. Nove mil e trezentas radiossondagens oficiais de Brasília, desde 2013, do arquivo IGRA da NOAA. O ERA5 de
2015 a 2026 em Zarr, lendo só o pedaço de cada dia. O GFS da NOAA em GRIB2, baixando só os bytes do vento. E, para o mapa de
risco, cobertura do solo, relevo, população e aeródromos.

**Slide 5 — Metodologia** [2:05–2:50]

São quatro blocos. Primeiro, a física: o balão sobe a taxa constante, estoura e desce mais rápido onde o ar é rarefeito; na
horizontal ele acompanha o vento, que eu interpolo em latitude, longitude e altitude e integro com Runge-Kutta de quarta ordem.
Segundo, o Monte Carlo: trezentas simulações por lançamento com um ruído de vento — e esse ruído não é chutado, ele é
calibrado com voos reais. Terceiro, machine learning: um modelo que aprende o erro do vento do modelo comparando com as
radiossondas, com divisão temporal e validação cruzada em blocos de tempo, sempre contra baselines. Quarto, o SIG: os pousos
viram hexágonos H3 cruzados com população, cobertura do solo e aeródromos.

**Slide 6 — Resultado 1: validação nacional** [2:50–3:30]

Simulei os 105 voos com o vento do GFS e comparei com onde cada sonda realmente estava. O erro mediano foi de 9,3 km, para
balões que andaram em média 63 km. Isso é 66% menos erro que a persistência, que é repetir a deriva média do sítio. E o erro
não cresce com a deriva: no Sul os balões andam mais de 100 km e o erro continua perto de 10. Em Brasília, com 19 voos
acompanhados até o chão, o erro mediano foi de 6,2 km.

**Slide 7 — Resultado 2: antecedência e calibração** [3:30–4:15]

Mas ninguém decide um lançamento com o vento de agora: decide dias antes. Então simulei os voos de Brasília com previsões de
um a cinco dias. O erro sobe de 8 km com um dia para 18 km com cinco. À direita está a calibração: com um ruído de 1 m/s,
metade dos voos cai na região de 50% — exatamente o prometido —, e para a de 90% acertar é preciso 1,5 m/s. A previsão diária
usa o ruído certo para cada antecedência, então a elipse de amanhã é menor que a de daqui a três dias, e as duas são honestas.

**Slide 8 — Resultado 3: machine learning** [4:15–4:55]

O ML tentou corrigir o vento da previsão de 48 horas do GFS, treinando em 2025 e testando em 2026. Comparei Ridge, Random
Forest, Gradient Boosting e uma rede neural com dois baselines. A validação cruzada escolheu o Ridge, e o erro do vento caiu só
uns 2%; na deriva, de 5,1 para 4,9 km. É um resultado pequeno, e eu acho ele importante: mostra que o erro que sobra no vento é
aleatório. Então o caminho certo não é corrigir, é tratar como incerteza — que é o que o Monte Carlo calibrado faz.

**Slide 9 — Resultado 4: quando lançar** [4:55–5:35]

Com onze anos de ERA5 simulei 44 mil voos a partir do campus Darcy Ribeiro. No verão o balão cai a oeste, no inverno a leste, e a
distância mediana vai de 30 a 67 km conforme o mês. Essa deriva muda de um ano para outro, acompanhando a Oscilação Quase-Bienal
da estratosfera. Cruzando com o SIG: como lançamos de dentro do Plano Piloto, a 13 km do Aeroporto de Brasília, no ano 16% dos
pousos caem em área habitada e 13% a até 5 km de um aeródromo. Abril e outubro são os piores meses, com o balão caindo mais perto
e sobre a cidade; maio, julho e agosto têm o menor risco e a melhor recuperação.

**Slide 10 — Produto** [5:35–6:05]

Tudo isso vira um produto que roda sozinho. Todo dia às sete da manhã o GitHub Actions baixa o GFS mais recente, simula os
próximos três dias com o ruído calibrado, calcula o risco do pouso e republica o site, feito em Quarto no GitHub Pages, com o
relatório completo, mapas H3 e os dados em GeoParquet. Código aberto, testes automáticos a cada push e reprodução com um comando.

**Slide 11 — Conclusão** [6:05–6:40]

Para concluir: física simples e vento aberto preveem o pouso com uns 9 km de erro, validado em voos reais; e, mais importante,
a incerteza é calibrada. O ML mostrou onde está o limite e o SIG transformou a previsão em decisão. As limitações: o histórico
GNSS do SondeHub ficou fechado, então tenho dez dias de voos — o IGRA compensa no volume —, e os parâmetros do balão do
Distrito Espacial ainda são assumidos. O próximo passo é validar com os nossos próprios voos. Obrigada!

---

### Dicas
- Se o tempo apertar: no slide 4, cite só os números grandes (105 voos, 9.313 sondagens, 11 anos); no slide 9, pule a QBO.
- Aponte para o QR code no slide 1 e no 11: a banca pode abrir o site durante a fala.
- Se perguntarem sobre os voos de Brasília com pouso completo, vá para a reserva 12.
