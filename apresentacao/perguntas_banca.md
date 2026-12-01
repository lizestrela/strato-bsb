# Perguntas prováveis da banca, com respostas

Organizadas pelos 6 critérios de avaliação. Os números vêm de `results/`.

## 1. Novidade e originalidade

**Já existem preditores de balão. O que o seu tem de diferente?**
Os preditores conhecidos, como o do SondeHub (Tawhiri, do CUSF), fazem uma única previsão determinística a partir do GFS. O StratoBSB acrescenta três coisas: a validação com voos reais de Brasília, com o erro medido (6,2 km de mediana); mapas mensais de probabilidade de pouso feitos com quase 15 mil simulações sobre o ERA5; e a comparação explícita entre vento diário e vento médio. Além disso, é aberto, roda sozinho todo dia e foi pensado para o DF e para o Distrito Espacial.

**Dá para usar em outro lugar?**
Sim. Basta trocar o sítio de lançamento e a estação de radiossondagem. ERA5, GFS e SondeHub cobrem o mundo inteiro.

## 2. Aspectos técnicos

**Por que um simulador físico e não só machine learning?**
Com poucos voos disponíveis, um modelo puramente de dados não teria com o que aprender, e a física já explica a maior parte da trajetória. O ML entra depois, para corrigir o erro que sobra, quando houver mais voos. Com só 19 voos, treinar ML agora não seria honesto.

**Quais alternativas você testou?**
Quatro: o vento do dia em todos os níveis (6,2 km de erro), o vento cortado em 50 hPa, ou seja, sem a estratosfera (9,4 km), a persistência da deriva média (18,3 km) e o vento médio mensal do ERA5 (32,4 km).

**Como você sabe que a física está certa?**
Há testes automáticos que rodam a cada push. Com vento nulo, o balão pousa no ponto de lançamento. Com vento constante, o deslocamento é igual ao vento vezes o tempo de voo, com erro abaixo de 1%. Reduzir o passo de integração não muda o resultado. As conversões entre u, v, velocidade e direção também são testadas.

## 3. Apresentação e domínio do projeto

**Por que o vento médio mensal foi tão ruim?**
A média cancela ventos de direções opostas e apaga os dias de vento forte, então a nuvem de pousos encolhe artificialmente: o raio que contém 90% dos pousos cai de cerca de 67 km para 38 km. Além disso, usei novembro de 2025 para prever voos de novembro de 2026, e o regime de ventos da estratosfera muda de um ano para outro (oscilação quase bienal).

**Por que GFS na validação e ERA5 nos mapas?**
O ERA5 fica disponível com alguns dias de atraso e só cobria até 23/11. Os voos validados são de 22/11 a 01/12, então usei a análise do GFS do mesmo horário. Para a climatologia de um ano inteiro, o ERA5 é a referência.

## 4. Relação com tecnologias espaciais

**Onde está a tecnologia espacial?**
Em três lugares. A posição dos balões vem de GNSS. O vento vem de reanálise e de previsão numérica, que assimilam dados de satélites meteorológicos. E o produto é para missões de balão estratosférico, que testam cargas úteis e tecnologia espacial a baixo custo.

**A escala é adequada?**
Sim. É regional (o DF e uns 100 km em volta), que é exatamente a escala de deriva de um balão. A grade de 0,25° do ERA5 e do GFS (~28 km) é compatível com derivas de dezenas de quilômetros.

## 5. Implementação e disponibilização

**Está funcionando?**
Sim. O site está publicado no GitHub Pages. O CI roda lint e testes a cada push. Um workflow agendado baixa todo dia a previsão do GFS, recalcula os próximos 3 lançamentos e republica o site, sem servidor e sem chave de API.

**Como alguém mantém ou atualiza?**
O README tem um comando para cada etapa (baixar dados, validar, gerar mapas e o site). Os parâmetros do sítio e do balão ficam num único lugar do código (`SITIOS` e `BALAO` em `climatologia.py`).

## 6. Viabilidade

**Quais são as limitações?**
A validação tem só uma semana de voos, porque o arquivo histórico do SondeHub deixou de aceitar acesso público. Os parâmetros do balão educacional foram assumidos. O terreno tem altitude constante. E radiossonda não é o mesmo balão do Distrito Espacial (massa, balão e paraquedas são diferentes).

**Quem usaria isso de verdade?**
O próprio Distrito Espacial, para escolher datas e preparar a equipe de recuperação, além de outros grupos de balões educacionais e de pesquisa. A ferramenta não substitui a autorização do DECEA: ela ajuda a preparar o pedido e a análise de segurança.

**Quais são os próximos passos?**
Incluir os voos reais do Distrito Espacial; treinar a correção por ML com intervalos de incerteza calibrados quando houver mais voos; adicionar camadas de risco (população, água, aeródromos) e de facilidade de recuperação (distância a estradas); e criar uma interface para escolher a data e o local do lançamento.
