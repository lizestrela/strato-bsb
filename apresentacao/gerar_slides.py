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

def ler(p):
    return json.loads((RAIZ / p).read_text())


val = ler("results/validacao/metricas.json")
vbr = ler("results/validacao_brasil/metricas.json")
lead = ler("results/validacao/antecedencia.json")
mlg = ler("results/ml/gfs/metricas.json")
mle = ler("results/ml/era5/metricas.json") if (RAIZ / "results/ml/era5/metricas.json").exists() else None
igra = ler("results/igra_resumo.json")
ris = ler("results/risco/indicadores.json")
_cl = sorted((RAIZ / "results/climatologia").glob("climatologia_UnB_Darcy_*_*.json"))
cli = json.loads(_cl[-1].read_text()) if _cl else ler("results/climatologia/climatologia_UnB_Darcy_2025.json")
cli25 = ler("results/climatologia/climatologia_UnB_Darcy_2025.json")
g, p50, mm, pe = (val["simulador_gfs"], val["simulador_gfs_vento_ate_50hPa"], val["vento_medio_mensal_era5"],
                  val["persistencia_deriva_media"])
dists = [e["distancia_mediana_km"] for e in cli["vento_diario"].values()]
anos = cli.get("anos", [2025, 2025])
n_traj = cli.get("n_pousos") or sum(e["n"] for e in cli["vento_diario"].values())
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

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
      "Onde o balão estratosférico vai cair? Previsão probabilística de pouso no DF, validada com radiossondas reais", 26, BRANCO)
caixa(s, Inches(0.8), Inches(5.4), Inches(9), Inches(1.0),
      ["Liz Stella Cunha Bernardes Monteiro", "Engenharia Aeroespacial · UnB · Distrito Espacial (LASE/UnB + AEB)"], 17, RGBColor(0xDD, 0xE4, 0xF0))
imagem(s, "qr_site.png", Inches(11.0), Inches(5.0), h=Inches(1.9))
caixa(s, Inches(10.4), Inches(6.9), Inches(2.8), Inches(0.4), "lizestrela.github.io/strato-bsb", 11, BRANCO, alinh=PP_ALIGN.CENTER)

# 2 — Problema e objetivo
s = base("Um balão sobe a 30 km e o vento decide onde ele cai", "1 · Problema e objetivo", 2)
caixa(s, Inches(0.6), Inches(1.7), Inches(6.4), Inches(5), [
    ("O Distrito Espacial lança balões com experimentos de estudantes e escolas do DF.", 18, CINZA, False),
    ("Subida até ~30 km, estouro e descida de paraquedas: em 2 a 3 horas a carga viaja dezenas de km, levada por ventos que mudam de direção com a altitude.", 18, CINZA, False),
    ("Saber antes onde ela cai decide:", 18, AZUL, True),
    ("• a segurança: cidades, o Aeroporto de Brasília e dezenas de pistas na região", 17, CINZA, False),
    ("• a recuperação da carga e dos dados", 17, CINZA, False),
    ("• o dia e o mês do lançamento", 17, CINZA, False),
])
retangulo(s, Inches(7.4), Inches(1.8), Inches(5.3), Inches(4.6), FUNDO)
caixa(s, Inches(7.7), Inches(2.0), Inches(4.8), Inches(4.3), [
    ("Objetivo", 20, LARANJA, True),
    ("Uma previsão de pouso aberta, diária e com incerteza confiável:", 16, CINZA, False),
    ("1. onde o balão cai amanhã (regiões de 50% e 90%)", 16, AZUL, True),
    ("2. quanto confiar: erro medido em voos reais", 16, AZUL, True),
    ("3. em que mês é mais seguro lançar", 16, AZUL, True),
    ("Pergunta central: as regiões de 50% e 90% acertam 50% e 90% das vezes?", 15, LARANJA, True),
])

# 3 — ODS e tecnologias espaciais
s = base("ODS e tecnologias espaciais no projeto", "2 · ODS e relação com o espaço", 3)
ods = [("ODS 9", "Inovação e infraestrutura", "Quase-espaço barato para testar cargas e subsistemas de satélite."),
       ("ODS 4", "Educação", "Lançamentos educacionais mais seguros com escolas do DF."),
       ("ODS 11", "Cidades", "Menos risco de queda em áreas habitadas e perto de aeródromos."),
       ("ODS 13", "Clima", "Radiossondas alimentam previsão e reanálise; recuperar sondas reduz lixo eletrônico.")]
for i, (a, b, c) in enumerate(ods):
    x = Inches(0.6 + i * 3.1)
    retangulo(s, x, Inches(1.8), Inches(2.9), Inches(0.75), AZUL)
    caixa(s, x + Inches(0.15), Inches(1.85), Inches(2.6), Inches(0.7), [(a, 22, BRANCO, True)])
    retangulo(s, x, Inches(2.55), Inches(2.9), Inches(2.1), FUNDO)
    caixa(s, x + Inches(0.15), Inches(2.62), Inches(2.6), Inches(2.0), [(b, 16, AZUL, True), (c, 14, CINZA, False)])
caixa(s, Inches(0.6), Inches(4.9), Inches(12.2), Inches(2.0), [
    ("Tecnologias espaciais usadas", 18, LARANJA, True),
    ("GNSS das radiossondas · Sentinel-1/2 (ESA WorldCover) · Copernicus DEM (radar TanDEM-X) · reanálise ERA5 e previsão GFS (assimilam satélites) · indexação H3", 15, CINZA, False),
    ("O produto serve a missões de quase-espaço do Distrito Espacial (UnB + AEB).", 15, AZUL, True),
])

# 4 — Dados
s = base("Dados: tudo aberto, lido direto da nuvem", "3 · Dados", 4)
itens = [(f"{vbr['voos_validados']} voos · {vbr['sitios']} sítios", "SondeHub: trajetórias GNSS reais (1 ponto/s) de radiossondas da América do Sul, 22/11–01/12/2026"),
         (f"{igra['sondagens']:,} sondagens".replace(",", "."), f"IGRA/NOAA: perfis oficiais de vento de Brasília, {igra['inicio'][:4]}–{igra['fim'][:4]}"),
         (f"ERA5 {anos[0]}–2026", "37 níveis de pressão, 0,25°, em Zarr (ARCO, Google Cloud): só o chunk de cada dia"),
         ("GFS (NOAA)", "análises e previsões de 1 a 5 dias em GRIB2 na AWS: só os bytes de u, v e altura"),
         ("SIG", "ESA WorldCover 10 m e Copernicus DEM (COG), população Kontur (H3), aeródromos OurAirports")]
for i, (a, b) in enumerate(itens):
    y = Inches(1.75 + i * 1.02)
    retangulo(s, Inches(0.6), y, Inches(0.12), Inches(0.8), LARANJA)
    caixa(s, Inches(0.9), y - Inches(0.05), Inches(3.6), Inches(0.9), [(a, 19, AZUL, True)])
    caixa(s, Inches(4.5), y, Inches(8.3), Inches(0.9), [(b, 15, CINZA, False)])

# 5 — Metodologia
s = base("Metodologia: física, incerteza calibrada, ML e SIG", "4 · Metodologia", 5)
passos = ["ETL\nlimpeza GNSS, IGRA, recorte de Zarr/GRIB/COG", "Física do voo\nsubida, estouro, descida · RK4, passo 10 s",
          "Monte Carlo\nσ do vento calibrado com voos reais", "ML (MOS)\ncorrige o vento com 9 mil sondagens",
          "Validação\nerro de pouso, cobertura 50/90%", "SIG H3\nrisco e recuperação por mês"]
for i, ptxt in enumerate(passos):
    x = Inches(0.6 + i * 2.08)
    destaque = i in (1, 2, 3)
    retangulo(s, x, Inches(1.8), Inches(1.95), Inches(1.75), AZUL if destaque else FUNDO)
    t1, t2 = ptxt.split("\n")
    caixa(s, x + Inches(0.1), Inches(1.9), Inches(1.75), Inches(1.6), [(t1, 16, BRANCO if destaque else AZUL, True), (t2, 12, BRANCO if destaque else CINZA, False)])
caixa(s, Inches(0.6), Inches(3.85), Inches(12.2), Inches(3.0), [
    ("dλ/dt = u / ((R+h)·cos φ),  dφ/dt = v / (R+h),  descida w(h) = w₀·√(ρ₀/ρ(h))", 17, AZUL, True),
    ("ML: regressão do resíduo (vento da sonda − vento do modelo) com Ridge, Random Forest, Gradient Boosting e MLP", 15, CINZA, False),
    ("Divisão temporal (treino 2025 → teste 2026 no GFS; 2015–2024 → 2025–26 no ERA5), validação cruzada em blocos de tempo, re-treino e teste único", 15, CINZA, False),
    ("Baselines sempre: persistência, vento sem correção, viés médio por camada", 15, CINZA, False),
    ("Hexágonos H3 r7 (~5 km²); buffer de aeródromos em SIRGAS 2000/UTM 23S; GeoParquet + DuckDB", 15, CINZA, False),
])

# 6 — Resultado 1: validação nacional
gb = vbr["simulador_gfs"]
s = base(f"Resultado 1: erro mediano de {br(gb['mediana_km'])} km em {vbr['voos_validados']} voos reais", "5 · Resultados", 6)
imagem(s, "validacao_brasil.png", Inches(0.4), Inches(1.6), w=Inches(8.6))
cartao(s, Inches(9.3), Inches(1.7), Inches(3.6), Inches(1.6), f"{br(gb['mediana_km'])} km", f"erro mediano (deriva típica {vbr['deriva_obs_mediana_km']:.0f} km)")
cartao(s, Inches(9.3), Inches(3.45), Inches(3.6), Inches(1.6), f"{100 * (1 - gb['mediana_km'] / vbr['persistencia_por_sitio']['mediana_km']):.0f}%", f"menos erro que a persistência ({br(vbr['persistencia_por_sitio']['mediana_km'])} km)")
cartao(s, Inches(9.3), Inches(5.2), Inches(3.6), Inches(1.6), f"{br(vbr['erro_relativo_mediano'] * 100, 0)}%", "erro relativo mediano: no Sul os balões andam >100 km e o erro segue ~10 km")

# 7 — Resultado 2: antecedência e calibração
s = base("Resultado 2: quanto confiar na previsão de 1 a 5 dias", "5 · Resultados", 7)
imagem(s, "antecedencia.png", Inches(0.4), Inches(1.55), w=Inches(7.4))
imagem(s, "calibracao.png", Inches(7.9), Inches(1.6), w=Inches(5.0))
c1 = vbr["calibracao_ruido_vento"]["1"]
caixa(s, Inches(7.9), Inches(4.9), Inches(5.0), Inches(2.0), [
    (f"Erro: {br(lead['24']['mediana_km'])} km com 1 dia → {br(lead['120']['mediana_km'])} km com 5 dias", 16, AZUL, True),
    (f"Com σ = 1 m/s, {c1['cobertura50'] * 100:.0f}% dos voos caem na região de 50% e {c1['cobertura90'] * 100:.0f}% na de 90%.", 14, CINZA, False),
    ("A previsão diária usa o σ calibrado de cada antecedência: a elipse é honesta.", 14, LARANJA, True),
])

# 8 — Resultado 3: ML
esc = mlg["modelo_escolhido_pela_cv"]
mg = mlg["modelos"]
s = base("Resultado 3: o ML mostra onde está o limite", "5 · Resultados · aprendizado de máquina", 8)
imagem(s, "ml_modelos.png", Inches(0.4), Inches(1.6), w=Inches(8.0))
caixa(s, Inches(8.7), Inches(1.7), Inches(4.3), Inches(5.2), [
    ("Correção do vento do GFS 48 h", 17, AZUL, True),
    (f"RMSE {br(mg['Sem correção']['rmse_vetorial_ms'], 2)} → {br(mg[esc]['rmse_vetorial_ms'], 2)} m/s ({esc}, escolhido pela validação cruzada)", 15, CINZA, False),
    (f"Deriva na subida: {br(mlg['erro_deriva_subida_teste']['cru']['mediana_km'])} → {br(mlg['erro_deriva_subida_teste'][esc]['mediana_km'])} km", 15, CINZA, False),
    ("Ganho pequeno e honesto: o erro do vento é quase todo aleatório.", 16, LARANJA, True),
    ("Conclusão de método: tratar como incerteza calibrada (Monte Carlo), não como viés a corrigir.", 15, AZUL, True),
    ("Variáveis mais importantes: o próprio vento do modelo e o contexto vertical.", 13, CINZA, False),
] + ([(f"ERA5 ({mle['sondagens_treino']:,} sondagens de treino): ".replace(",", ".")
       + f"{br(mle['modelos']['Sem correção']['rmse_vetorial_ms'], 2)} → "
       f"{br(mle['modelos'][mle['modelo_escolhido_pela_cv']]['rmse_vetorial_ms'], 2)} m/s; o intervalo de 80% cobriu "
       f"{mle['incerteza_quantilica']['u']['cobertura_intervalo_80'] * 100:.0f}% (calibrado)", 13, CINZA, False)] if mle else []))

# 9 — Resultado 4: climatologia e risco
s = base(f"Resultado 4: quando e de onde lançar (ERA5 {anos[0]}–{anos[1]} + SIG)", "5 · Resultados", 9)
imagem(s, "risco_mensal.png", Inches(0.4), Inches(1.6), w=Inches(7.8))
rec = ", ".join(MESES[m - 1] for m in ris.get("meses_recomendados", []))
caixa(s, Inches(8.5), Inches(1.7), Inches(4.5), Inches(5.2), [
    (f"{n_traj:,} pousos simulados".replace(",", "."), 18, AZUL, True),
    (f"Distância mediana de {min(dists):.0f} a {max(dists):.0f} km conforme o mês: oeste no verão, leste no inverno", 14, CINZA, False),
    ("A deriva muda entre anos com a Oscilação Quase-Bienal", 14, CINZA, False),
    (f"No ano: {br(ris['ano']['p_area_habitada_pct'])}% dos pousos em área habitada, {br(ris['ano']['p_ate5km_aerodromo_pct'])}% a ≤5 km de aeródromo", 14, CINZA, False),
    (f"Melhores meses (menor risco, melhor recuperação): {rec}", 16, LARANJA, True),
    ("Lançamos do Plano Piloto, a 13 km do Aeroporto de Brasília: escolher o dia pela previsão importa.", 14, AZUL, True),
])

# 10 — Produto e implementação
s = base("Produto: previsão diária automática e site aberto", "6 · Implementação e disponibilização", 10)
imagem(s, "previsao.png", Inches(0.5), Inches(1.5), h=Inches(5.45))
caixa(s, Inches(6.6), Inches(1.7), Inches(6.3), Inches(5.2), [
    ("Como funciona", 19, AZUL, True),
    ("• Todo dia, o GitHub Actions baixa o GFS mais recente da NOAA", 15, CINZA, False),
    ("• 300 simulações por lançamento para os próximos 3 dias, com σ por antecedência", 15, CINZA, False),
    ("• Indicadores de risco do pouso (área habitada, aeródromos, recuperação)", 15, CINZA, False),
    ("• Site em Quarto no GitHub Pages: relatório, mapas H3, dados em GeoParquet", 15, CINZA, False),
    ("CI com ruff + pytest a cada push · uv para reproduzir · código MIT", 15, AZUL, True),
    ("lizestrela.github.io/strato-bsb", 18, LARANJA, True),
])

# 11 — Conclusão
s = base("Conclusão, limitações e próximos passos", "7 · Conclusão", 11)
caixa(s, Inches(0.6), Inches(1.7), Inches(6.2), Inches(5.2), [
    ("Conclusão", 20, AZUL, True),
    (f"Física simples + vento de previsão aberto preveem o pouso com ~{gb['mediana_km']:.0f} km de erro, validado em {vbr['voos_validados']} voos reais de {vbr['sitios']} sítios.", 16, CINZA, False),
    ("A incerteza é calibrada: as regiões de 50% e 90% acertam na proporção certa, inclusive com dias de antecedência.", 16, CINZA, False),
    ("O ML mostrou o limite (erro aleatório do vento) e o SIG transformou a previsão em decisão: onde e quando lançar.", 16, CINZA, False),
])
caixa(s, Inches(7.1), Inches(1.7), Inches(4.0), Inches(5.2), [
    ("Limitações", 18, LARANJA, True),
    ("• Histórico GNSS do SondeHub fechado: 10 dias de voos (o IGRA cobre o volume)", 13, CINZA, False),
    ("• Parâmetros do balão do Distrito Espacial ainda assumidos", 13, CINZA, False),
    ("• Índice de risco simples; não substitui o DECEA", 13, CINZA, False),
    ("Próximos passos", 18, AZUL, True),
    ("• Voos reais do Distrito Espacial como validação", 13, CINZA, False),
    ("• Conjunto GEFS no lugar do ruído gaussiano", 13, CINZA, False),
    ("• Base pública no Hugging Face/Zenodo", 13, CINZA, False),
])
imagem(s, "qr_site.png", Inches(11.3), Inches(4.2), h=Inches(1.8))
caixa(s, Inches(10.9), Inches(6.0), Inches(2.4), Inches(0.5), "site do projeto", 12, CINZA, alinh=PP_ALIGN.CENTER)

# Reservas
s = base(f"Reserva: validação em Brasília ({g['n']} voos, pouso completo)", "Reserva", 12)
imagem(s, "validacao_mapa.png", Inches(0.4), Inches(1.5), h=Inches(5.4))
imagem(s, "validacao_erros.png", Inches(6.0), Inches(2.0), w=Inches(7.0))
s = base("Reserva: onde o vento do modelo erra", "Reserva", 13)
imagem(s, "vento_camadas.png", Inches(3.2), Inches(1.5), h=Inches(5.45))
s = base("Reserva: série temporal da deriva e a QBO", "Reserva", 14)
imagem(s, "serie_qbo.png", Inches(1.4), Inches(1.5), h=Inches(5.4))
s = base("Reserva: densidade de pousos por mês", "Reserva", 15)
imagem(s, "climatologia_mensal.png", Inches(2.4), Inches(1.45), h=Inches(5.5))
s = base("Reserva: vento médio por mês e altitude", "Reserva", 16)
imagem(s, "perfil_vento.png", Inches(2.4), Inches(1.5), h=Inches(5.4))
s = base("Reserva: vento diário × vento médio mensal", "Reserva", 17)
imagem(s, "diario_vs_mensal.png", Inches(1.4), Inches(1.7), w=Inches(10.5))

prs.save(RAIZ / "apresentacao" / "StratoBSB_apresentacao.pptx")
print("ok")
