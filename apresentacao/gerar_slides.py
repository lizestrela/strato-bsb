"""Gera apresentacao/StratoBSB_apresentacao.pptx (16:9) a partir dos resultados em results/."""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parents[1]
FIG = RAIZ / "results" / "figuras"
AZUL = RGBColor(0x1B, 0x3A, 0x6B)
LARANJA = RGBColor(0xE0, 0x7A, 0x1F)
CINZA = RGBColor(0x5F, 0x66, 0x72)
BRANCO = RGBColor(0xFF, 0xFF, 0xFF)
FUNDO = RGBColor(0xF3, 0xF5, 0xF8)

val = json.loads((RAIZ / "results/validacao/metricas.json").read_text())
cli = json.loads((RAIZ / "results/climatologia/climatologia_FCTE_Gama_2025.json").read_text())
g, p50, mm, pe = (val["simulador_gfs"], val["simulador_gfs_vento_ate_50hPa"], val["vento_medio_mensal_era5"],
                  val["persistencia_deriva_media"])
dists = [e["distancia_mediana_km"] for e in cli["vento_diario"].values()]
r_d = sum(e["raio_dispersao_r90_km"] for e in cli["vento_diario"].values()) / 12
r_m = sum(e["raio_dispersao_r90_km"] for e in cli["vento_medio_mensal"].values()) / 12
n_traj = sum(e["n"] for e in cli["vento_diario"].values())

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
W, H = prs.slide_width, prs.slide_height
def br(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


VAZIO = prs.slide_layouts[6]


def caixa(slide, x, y, w, h, texto="", tam=18, cor=CINZA, negrito=False, alinh=PP_ALIGN.LEFT, fonte="Calibri"):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    linhas = texto if isinstance(texto, list) else [texto]
    for i, ln in enumerate(linhas):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if isinstance(ln, tuple):
            ln, t2, c2, n2 = ln
        else:
            t2, c2, n2 = tam, cor, negrito
        p.text = ln
        p.alignment = alinh
        p.space_after = Pt(6)
        for r in p.runs:
            r.font.size = Pt(t2)
            r.font.color.rgb = c2
            r.font.bold = n2
            r.font.name = fonte
    return tb


def retangulo(slide, x, y, w, h, cor):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = cor
    s.line.fill.background()
    return s


def base(titulo, kicker="", numero=None):
    s = prs.slides.add_slide(VAZIO)
    retangulo(s, 0, 0, W, Inches(0.12), AZUL)
    if kicker:
        caixa(s, Inches(0.6), Inches(0.35), Inches(12), Inches(0.4), kicker.upper(), 13, LARANJA, True)
    caixa(s, Inches(0.6), Inches(0.68), Inches(12.2), Inches(0.9), titulo, 30, AZUL, True)
    caixa(s, Inches(0.6), Inches(7.0), Inches(9), Inches(0.35), "StratoBSB · Liz Stella Cunha Bernardes Monteiro · FTL Brasil 2026", 10, CINZA)
    if numero:
        caixa(s, Inches(12.2), Inches(7.0), Inches(0.6), Inches(0.35), str(numero), 10, CINZA, alinh=PP_ALIGN.RIGHT)
    return s


def imagem(slide, nome, x, y, w=None, h=None):
    return slide.shapes.add_picture(str(FIG / nome), x, y, width=w, height=h)


def cartao(slide, x, y, w, h, numero, legenda):
    r = retangulo(slide, x, y, w, h, FUNDO)
    r.shadow.inherit = False
    caixa(slide, x + Inches(0.2), y + Inches(0.12), w - Inches(0.4), Inches(0.8), numero, 32, AZUL, True)
    caixa(slide, x + Inches(0.2), y + Inches(0.95), w - Inches(0.4), h - Inches(1.0), legenda, 13, CINZA)


# 1 — Título
s = prs.slides.add_slide(VAZIO)
retangulo(s, 0, 0, W, H, AZUL)
caixa(s, Inches(0.8), Inches(0.7), Inches(11), Inches(0.5), "FUTURE TECH LEADERS BRASIL 2026 · SPACE TECH BOOTCAMP · PNUD · AEB", 14, RGBColor(0xC8, 0xD3, 0xE6), True)
caixa(s, Inches(0.8), Inches(2.0), Inches(11.5), Inches(1.3), "StratoBSB", 66, BRANCO, True)
caixa(s, Inches(0.8), Inches(3.3), Inches(11.5), Inches(1.4),
      "Onde o balão estratosférico vai cair? Previsão de trajetória e de zonas de pouso no DF com física de voo, ERA5, GFS e radiossondas reais", 24, BRANCO)
caixa(s, Inches(0.8), Inches(5.4), Inches(9), Inches(1.0),
      ["Liz Stella Cunha Bernardes Monteiro", "Engenharia Aeroespacial · UnB · Distrito Espacial (LASE/UnB + AEB)"], 17, RGBColor(0xDD, 0xE4, 0xF0))
imagem(s, "qr_site.png", Inches(11.0), Inches(5.0), h=Inches(1.9))
caixa(s, Inches(10.4), Inches(6.9), Inches(2.8), Inches(0.4), "lizestrela.github.io/strato-bsb", 11, BRANCO, alinh=PP_ALIGN.CENTER)

# 2 — Problema e objetivo
s = base("Um balão sobe a 30 km e o vento decide onde ele cai", "1 · Problema e objetivo", 2)
caixa(s, Inches(0.6), Inches(1.7), Inches(6.4), Inches(5), [
    ("O Distrito Espacial lança balões com experimentos de estudantes e escolas do DF.", 18, CINZA, False),
    ("Subida até ~30 km, estouro e descida de paraquedas: a carga viaja dezenas de km, levada por ventos que mudam de direção com a altitude.", 18, CINZA, False),
    ("Saber antes onde ela cai é questão de:", 18, AZUL, True),
    ("• segurança: cidades, Lago Paranoá, aeródromos, espaço aéreo de Brasília", 17, CINZA, False),
    ("• recuperação da carga e dos dados", 17, CINZA, False),
    ("• planejamento da autorização junto ao DECEA", 17, CINZA, False),
])
r = retangulo(s, Inches(7.4), Inches(1.8), Inches(5.3), Inches(4.6), FUNDO)
caixa(s, Inches(7.7), Inches(2.0), Inches(4.8), Inches(4.3), [
    ("Objetivo", 20, LARANJA, True),
    ("Um simulador físico de voo, alimentado por ventos de reanálise e de previsão e validado com voos reais, que entrega:", 16, CINZA, False),
    ("1. o pouso provável de um lançamento", 16, AZUL, True),
    ("2. mapas mensais de onde os balões caem", 16, AZUL, True),
    ("3. previsão atualizada todo dia, de forma automática", 16, AZUL, True),
])

# 3 — ODS
s = base("Relação com os Objetivos de Desenvolvimento Sustentável", "2 · ODS", 3)
ods = [("ODS 9", "Indústria, inovação e infraestrutura", "Ferramenta aberta para missões de balão, a porta de entrada mais barata para a capacidade espacial nacional."),
       ("ODS 4", "Educação de qualidade", "Apoia o Distrito Espacial, que leva experimentos de estudantes e escolas do DF à estratosfera."),
       ("ODS 11", "Cidades sustentáveis", "Escolher janelas de lançamento que evitam pousos em áreas urbanas, água e perto do Aeroporto de Brasília."),
       ("ODS 17", "Parcerias", "Dados abertos (SondeHub, Copernicus, NOAA) e parceria UnB, AEB e PNUD.")]
for i, (a, b, c) in enumerate(ods):
    x = Inches(0.6 + i * 3.1)
    retangulo(s, x, Inches(2.0), Inches(2.9), Inches(0.9), AZUL)
    caixa(s, x + Inches(0.15), Inches(2.08), Inches(2.6), Inches(0.8), [(a, 24, BRANCO, True)])
    retangulo(s, x, Inches(2.9), Inches(2.9), Inches(3.4), FUNDO)
    caixa(s, x + Inches(0.15), Inches(3.0), Inches(2.6), Inches(3.2), [(b, 17, AZUL, True), (c, 15, CINZA, False)])

# 4 — Dados
s = base("Dados: GNSS, reanálise e previsão, tudo aberto", "3 · Dados", 4)
linhas = [("Radiossondas de Brasília (SondeHub)", f"{g['n']} voos reais com posição GNSS a cada segundo (22/11 a 01/12/2026), lançados do Aeroporto de Brasília", "API pública · JSON · CC BY-SA"),
          ("ERA5 (Copernicus/ECMWF)", "Vento u, v em 37 níveis (1000 a 1 hPa), grade de 0,25°, todos os dias de 2025 às 12 UTC (9h de Brasília)", "ARCO-ERA5 · Zarr na nuvem"),
          ("GFS (NOAA)", "Análises para validar e previsões até 72 h para o produto diário, até 0,01 hPa", "AWS Open Data · GRIB2")]
for i, (a, b, c) in enumerate(linhas):
    y = Inches(1.9 + i * 1.5)
    retangulo(s, Inches(0.6), y, Inches(0.12), Inches(1.2), LARANJA)
    caixa(s, Inches(0.9), y, Inches(11.8), Inches(1.3), [(a, 20, AZUL, True), (b, 16, CINZA, False), (c, 13, LARANJA, True)])
caixa(s, Inches(0.9), Inches(6.35), Inches(11.8), Inches(0.6),
      "Vento: velocidade = √(u² + v²) · direção = (270° − atan2(v, u)) mod 360 · o simulador usa u e v diretamente", 14, CINZA)

# 5 — Metodologia
s = base("Metodologia: da física do voo ao produto", "4 · Metodologia", 5)
passos = ["Dados\nvoos GNSS + vento", "Limpeza\nduplicatas, saltos, pré-lançamento e pós-pouso", "Física do voo\nsubida, estouro, descida · RK4",
          "Validação\npouso previsto × real", "Monte Carlo\nincerteza do balão e do vento", "Produtos\nmapas mensais + previsão diária"]
for i, ptxt in enumerate(passos):
    x = Inches(0.6 + i * 2.08)
    retangulo(s, x, Inches(1.9), Inches(1.95), Inches(1.6), AZUL if i in (2, 3) else FUNDO)
    t1, t2 = ptxt.split("\n")
    corT = BRANCO if i in (2, 3) else AZUL
    corS = BRANCO if i in (2, 3) else CINZA
    caixa(s, x + Inches(0.1), Inches(2.0), Inches(1.75), Inches(1.5), [(t1, 16, corT, True), (t2, 12, corS, False)])
caixa(s, Inches(0.6), Inches(3.9), Inches(12.2), Inches(2.9), [
    ("O balão acompanha o vento:  dλ/dt = u / ((R+h)·cos φ),  dφ/dt = v / (R+h)", 17, AZUL, True),
    ("Subida a taxa constante · estouro na altitude-alvo · descida  w(h) = w₀·√(ρ₀/ρ(h))  com a atmosfera padrão", 17, AZUL, True),
    ("Vento interpolado em latitude, longitude e altitude; integração Runge-Kutta de 4ª ordem, passo de 10 s, vetorizada", 15, CINZA, False),
    ("Validação: parâmetros de cada voo medidos na própria telemetria · Mapas: balão educacional típico (subida 5 m/s, estouro 28 km, descida 5,5 m/s)", 15, CINZA, False),
    ("Testes automáticos: vento nulo → pousa no lançamento; vento constante → deslocamento = vento × tempo; convergência do passo", 15, CINZA, False),
])

# 6 — Validação
s = base(f"Resultado 1: o simulador acerta o pouso com erro mediano de {br(g['mediana_km'])} km", "5 · Resultados", 6)
imagem(s, "validacao_mapa.png", Inches(0.5), Inches(1.6), h=Inches(5.35))
cartao(s, Inches(6.3), Inches(1.8), Inches(3.2), Inches(2.1), f"{br(g['mediana_km'])} km", f"erro mediano do pouso previsto ({g['n']} voos reais)")
cartao(s, Inches(9.7), Inches(1.8), Inches(3.2), Inches(2.1), f"{val['deriva_observada_mediana_km']:.0f} km", "deriva mediana observada entre lançamento e pouso")
cartao(s, Inches(6.3), Inches(4.1), Inches(3.2), Inches(2.1), f"{100 * (1 - g['mediana_km'] / pe['mediana_km']):.0f}%", f"menos erro que repetir a deriva média ({br(pe['mediana_km'])} km)")
cartao(s, Inches(9.7), Inches(4.1), Inches(3.2), Inches(2.1), f"P90 {g['p90_km']:.0f} km", "9 em cada 10 pousos previstos com erro menor que isso")

# 7 — Abordagens
s = base("Vento do dia × vento médio: a estratosfera importa", "5 · Resultados", 7)
imagem(s, "validacao_erros.png", Inches(0.4), Inches(1.6), w=Inches(7.6))
caixa(s, Inches(8.3), Inches(1.8), Inches(4.6), Inches(5), [
    ("Abordagens comparadas", 19, AZUL, True),
    (f"• Vento do dia, todos os níveis: {br(g['mediana_km'])} km", 16, CINZA, False),
    (f"• Cortando o vento acima de 20 km (50 hPa): {br(p50['mediana_km'])} km", 16, CINZA, False),
    (f"• Persistência da deriva média: {br(pe['mediana_km'])} km", 16, CINZA, False),
    (f"• Vento médio mensal (ERA5): {br(mm['mediana_km'])} km", 16, CINZA, False),
    ("O vento médio do mês erra mais que a persistência: o regime de ventos da estratosfera muda de um ano para outro, e a média apaga os dias de vento forte.", 15, LARANJA, True),
])

# 8 — Mapas mensais
s = base("Resultado 2: onde um balão lançado da FCTE às 9h tende a cair", "5 · Resultados", 8)
imagem(s, "climatologia_mensal.png", Inches(0.4), Inches(1.5), h=Inches(5.45))
caixa(s, Inches(7.4), Inches(1.7), Inches(5.5), Inches(5.2), [
    (f"{n_traj:,} trajetórias simuladas".replace(",", "."), 19, AZUL, True),
    ("ERA5, todos os dias de 2025, 40 lançamentos por dia", 15, CINZA, False),
    (f"• Distância mediana: {min(dists):.0f} a {max(dists):.0f} km, conforme o mês", 16, CINZA, False),
    ("• Verão: pousos a oeste (estratosfera com vento de leste)", 16, CINZA, False),
    ("• Inverno: pousos a leste (jato de oeste na alta troposfera)", 16, CINZA, False),
    ("• Out–nov: os ventos se compensam e o balão cai mais perto", 16, CINZA, False),
    (f"• Com o vento médio do mês, 90% dos pousos caberiam em ~{r_m:.0f} km; com o vento real do dia, ~{r_d:.0f} km", 16, LARANJA, True),
])

# 9 — Produto
s = base("Resultado 3: previsão do próximo lançamento, atualizada todo dia", "5 · Produto e disponibilização", 9)
imagem(s, "previsao.png", Inches(0.5), Inches(1.5), h=Inches(5.45))
caixa(s, Inches(6.6), Inches(1.7), Inches(6.3), Inches(5.2), [
    ("Como funciona", 19, AZUL, True),
    ("• Todo dia, um workflow do GitHub Actions baixa a previsão GFS mais recente da NOAA", 16, CINZA, False),
    ("• Roda 300 simulações de um lançamento da FCTE às 9h para os próximos 3 dias", 16, CINZA, False),
    ("• Republica o site com as áreas de 50% e 90% de chance de pouso", 16, CINZA, False),
    ("Sem servidor e sem chave de API: GitHub Pages + Actions", 16, AZUL, True),
    ("Código aberto (MIT), testes no CI a cada push, README com reprodução em um comando por etapa", 15, CINZA, False),
    ("lizestrela.github.io/strato-bsb", 18, LARANJA, True),
])

# 10 — Conclusão
s = base("Conclusão, limitações e próximos passos", "6 · Conclusão", 10)
caixa(s, Inches(0.6), Inches(1.7), Inches(6.2), Inches(5.2), [
    ("Conclusão", 20, AZUL, True),
    (f"Física simples + vento do dia em todos os níveis até a estratosfera previu o pouso de {g['n']} radiossondas reais com erro mediano de {br(g['mediana_km'])} km (deriva de ~{val['deriva_observada_mediana_km']:.0f} km).", 16, CINZA, False),
    ("Médias mensais e regras de dedo erram de 3 a 5 vezes mais.", 16, CINZA, False),
    ("O Distrito Espacial ganha mapas mensais para escolher a janela de lançamento e uma previsão diária para cada voo.", 16, CINZA, False),
])
caixa(s, Inches(7.1), Inches(1.7), Inches(4.0), Inches(5.2), [
    ("Limitações", 18, LARANJA, True),
    ("• Validação com 1 semana de voos: o arquivo histórico do SondeHub saiu do acesso público", 14, CINZA, False),
    ("• Balão educacional com parâmetros assumidos", 14, CINZA, False),
    ("• Terreno com altitude constante", 14, CINZA, False),
    ("Próximos passos", 18, AZUL, True),
    ("• Voos reais do Distrito Espacial", 14, CINZA, False),
    ("• Correção do erro por machine learning com mais voos", 14, CINZA, False),
    ("• Camadas de risco e de recuperação", 14, CINZA, False),
])
imagem(s, "qr_site.png", Inches(11.3), Inches(4.2), h=Inches(1.8))
caixa(s, Inches(10.9), Inches(6.0), Inches(2.4), Inches(0.5), "site do projeto", 12, CINZA, alinh=PP_ALIGN.CENTER)
caixa(s, Inches(0.6), Inches(6.45), Inches(10), Inches(0.5),
      "Ferramenta acadêmica de planejamento: não substitui as autorizações do DECEA nem a análise de segurança da missão.", 11, CINZA)

# Reserva
s = base("Reserva: por que a direção muda ao longo do ano", "Reserva", 11)
imagem(s, "perfil_vento.png", Inches(2.4), Inches(1.5), h=Inches(5.4))
s = base("Reserva: vento diário × vento médio mensal", "Reserva", 12)
imagem(s, "diario_vs_mensal.png", Inches(1.4), Inches(1.7), w=Inches(10.5))

prs.save(RAIZ / "apresentacao" / "StratoBSB_apresentacao.pptx")
print("ok")
