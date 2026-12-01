# Roteiro de fala: StratoBSB (6 minutos)

Ritmo: cerca de 130 palavras por minuto. Os tempos entre colchetes são acumulados. Os números vêm de `results/` (versão de 01/12/2026).

---

**Slide 1: Título** [0:00–0:20]

Boa noite. Eu sou a Liz, estudante de Engenharia Aeroespacial na UnB e parte do Distrito Espacial, o projeto de balões estratosféricos do LASE com a AEB. Meu projeto final se chama StratoBSB e responde uma pergunta bem concreta: onde o balão vai cair?

**Slide 2: Problema e objetivo** [0:20–1:05]

No Distrito Espacial, estudantes e escolas do DF mandam experimentos para a estratosfera. O balão sobe até uns 30 km, estoura e desce de paraquedas. Nesse caminho, a carga viaja dezenas de quilômetros, levada por ventos que mudam de direção conforme a altitude.

Saber antes onde ela vai cair é uma questão de segurança, porque temos cidades, o Lago Paranoá e o Aeroporto de Brasília por perto. Também é uma questão de recuperar a carga e de planejar a autorização junto ao DECEA.

O meu objetivo foi construir um simulador físico de voo, alimentado por dados de vento, validado com voos reais, que entregue três coisas: o pouso provável de um lançamento, mapas mensais de onde os balões caem e uma previsão que se atualiza sozinha todo dia.

**Slide 3: ODS** [1:05–1:30]

O projeto conversa com quatro ODS. O 9, porque balões são a porta de entrada mais barata para a capacidade espacial. O 4, porque apoia um projeto educacional com escolas. O 11, porque ajuda a evitar pousos em cidades, na água e perto do aeroporto. E o 17, porque tudo é feito com dados abertos e com a parceria UnB, AEB e PNUD.

**Slide 4: Dados** [1:30–2:05]

Usei três fontes abertas. A primeira são as radiossondas lançadas duas vezes por dia do Aeroporto de Brasília: são balões meteorológicos com GPS, e a rede SondeHub guarda a trajetória de cada um, segundo a segundo. Usei 19 voos reais, de 22 de novembro até hoje.

A segunda é o ERA5, a reanálise do Copernicus: vento em 37 níveis de pressão, do chão até a estratosfera, para todos os dias de 2025.

A terceira é o GFS da NOAA, que traz análises para validar e previsões para o produto diário. O ERA5 entrega o vento em componentes u e v, e eu calculo a velocidade e a direção a partir delas, como o professor sugeriu.

**Slide 5: Metodologia** [2:05–2:50]

O fluxo é este. Primeiro limpo a telemetria: tiro pontos duplicados, saltos impossíveis e o trecho em que a sonda já está no chão.

Depois vem a física. O balão acompanha o vento na horizontal; na vertical, sobe a uma taxa constante, estoura numa altitude-alvo e desce com a velocidade aumentando quando o ar fica mais rarefeito. Integro isso com Runge-Kutta de quarta ordem, com passo de 10 segundos, e o vento é interpolado em latitude, longitude e altitude.

Para validar, cada voo real é simulado com os parâmetros medidos na própria telemetria. Para os mapas, uso Monte Carlo: milhares de simulações com variações no balão e no vento. O código tem testes automáticos da física.

**Slide 6: Resultado 1, validação** [2:50–3:35]

Este é o resultado principal. Em cinza estão as trajetórias reais; em laranja, as simuladas. O erro mediano no ponto de pouso foi de 6,2 km, para balões que se deslocaram em média uns 19 km. Em 9 de cada 10 voos o erro ficou abaixo de 11 km.

Para comparar, se eu simplesmente repetisse a deriva média dos outros voos, o erro seria de 18 km. O simulador erra 66% menos.

**Slide 7: Comparação de abordagens** [3:35–4:15]

Também testei alternativas. Se eu corto o vento acima de 20 km de altitude, o erro sobe para 9,4 km: a estratosfera importa.

Testei também usar o vento médio do mês, que reduz muito o custo de cálculo. O resultado piorou bastante: 32 km de erro. A média apaga os dias de vento forte, e o regime de ventos na estratosfera muda de um ano para outro. Por isso o produto usa o vento do dia.

**Slide 8: Resultado 2, mapas mensais** [4:15–4:55]

Com o ERA5 de 2025, simulei 40 lançamentos por dia a partir da FCTE, no Gama, às 9h: quase 15 mil trajetórias. A distância mediana de pouso vai de 32 km em outubro a 66 km em junho.

O padrão é claro. No verão, o balão cai a oeste, porque a estratosfera tem vento de leste. No inverno, cai a leste, por causa do jato de oeste na alta troposfera. Em outubro e novembro esses ventos se compensam e ele cai mais perto. Isso ajuda o Distrito Espacial a escolher a melhor janela de lançamento.

**Slide 9: Resultado 3, previsão diária** [4:55–5:30]

E o produto operacional. Todo dia, um workflow no GitHub baixa a previsão mais nova da NOAA, roda 300 simulações para um lançamento da FCTE nos próximos três dias e atualiza o site com as áreas de 50% e 90% de chance de pouso. Para amanhã às 9h, por exemplo, o pouso previsto fica a uns 44 km, ao norte. Tudo funciona sem servidor e sem chave de API, com código aberto.

**Slide 10: Conclusão** [5:30–6:00]

Para concluir: uma física simples, com o vento do dia em todos os níveis até a estratosfera, previu o pouso de voos reais com erro de cerca de 6 km. Médias e regras de dedo erram de três a cinco vezes mais.

As limitações: a validação cobre só uma semana de voos, porque o arquivo histórico do SondeHub deixou de ser público, e os parâmetros do balão educacional ainda são estimados. Os próximos passos são usar os voos reais do Distrito Espacial e treinar uma correção por machine learning quando houver mais voos.

O site e o código estão no QR code. Obrigada!

---

## Dicas para a apresentação

- Abra antes o site `https://lizestrela.github.io/strato-bsb/`, para mostrar o mapa interativo se sobrar tempo ou se a banca pedir.
- Se o tempo apertar, encurte o slide 5 (metodologia) e o slide 3 (ODS).
- Os slides 11 e 12 são de reserva, para responder perguntas sobre o padrão do vento e sobre diário × mensal.
