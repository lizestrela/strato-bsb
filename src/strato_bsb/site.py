"""Gera o site estático (storytelling) em site/: index.html, previsao.html e cópia das figuras."""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SITE = RAIZ / "site"
REPO = "https://github.com/lizestrela/strato-bsb"

CSS = """
:root{--azul:#1B3A6B;--laranja:#E07A1F;--cinza:#5f6672;--fundo:#f6f7f9}
*{box-sizing:border-box}body{margin:0;font-family:Inter,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:#1d2330;line-height:1.6;background:#fff}
header.hero{background:linear-gradient(160deg,#0f2447 0%,#1B3A6B 60%,#2b5597 100%);color:#fff;padding:72px 24px 56px}
.hero .wrap{max-width:980px;margin:0 auto}.hero h1{font-size:3rem;margin:0 0 8px;letter-spacing:-.02em}
.hero p.sub{font-size:1.35rem;opacity:.95;margin:0 0 18px;max-width:760px}.hero .meta{opacity:.8;font-size:.95rem}
.hero a.btn{display:inline-block;margin:18px 10px 0 0;padding:10px 16px;border-radius:8px;background:#fff;color:var(--azul);text-decoration:none;font-weight:600}
.hero a.btn.alt{background:transparent;color:#fff;border:1px solid rgba(255,255,255,.6)}
nav{position:sticky;top:0;background:#fff;border-bottom:1px solid #e3e6eb;z-index:10}
nav .wrap{max-width:980px;margin:0 auto;padding:10px 24px;display:flex;gap:18px;flex-wrap:wrap;font-size:.92rem}
nav a{color:var(--cinza);text-decoration:none}nav a:hover{color:var(--azul)}
section{max-width:980px;margin:0 auto;padding:44px 24px;border-bottom:1px solid #eef0f3}
section h2{color:var(--azul);font-size:1.75rem;margin:0 0 6px}section .kicker{color:var(--laranja);font-weight:700;text-transform:uppercase;font-size:.8rem;letter-spacing:.08em}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin:18px 0}
.card{background:var(--fundo);border-radius:10px;padding:16px}.card b{color:var(--azul)}
.num{font-size:2.1rem;font-weight:800;color:var(--azul);line-height:1.1}.num small{font-size:1rem;color:var(--cinza);font-weight:600}
figure{margin:18px 0}figure img{width:100%;border-radius:8px;border:1px solid #e3e6eb}figcaption{color:var(--cinza);font-size:.9rem;margin-top:6px}
table{border-collapse:collapse;width:100%;font-size:.92rem;margin:12px 0}th,td{padding:7px 9px;border-bottom:1px solid #e3e6eb;text-align:left}th{background:var(--fundo);color:var(--azul)}
.flow{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:16px 0}.flow div{background:var(--fundo);border-left:4px solid var(--azul);padding:10px 12px;border-radius:6px;font-size:.92rem;flex:1 1 150px}
.eq{background:var(--fundo);border-radius:8px;padding:10px 14px;font-family:Cambria,Georgia,serif;font-size:1.05rem}
iframe{width:100%;height:560px;border:1px solid #e3e6eb;border-radius:10px}
.aviso{background:#fff6ec;border-left:4px solid var(--laranja);padding:12px 14px;border-radius:6px;font-size:.92rem}
.ods{display:flex;gap:10px;flex-wrap:wrap}.ods span{background:var(--azul);color:#fff;border-radius:6px;padding:6px 10px;font-weight:700;font-size:.9rem}
footer{max-width:980px;margin:0 auto;padding:30px 24px 60px;color:var(--cinza);font-size:.85rem}
"""

DISCLAIMER = ("Ferramenta acadêmica de planejamento. Não substitui as autorizações e coordenações exigidas pelo "
              "DECEA para lançamento de balões livres não tripulados nem a análise de segurança da missão.")


def br(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def _ler(p):
    return json.loads((RAIZ / p).read_text())


def gerar():
    SITE.mkdir(exist_ok=True)
    (SITE / "figuras").mkdir(exist_ok=True)
    for f in (RAIZ / "results" / "figuras").glob("*.png"):
        shutil.copy(f, SITE / "figuras" / f.name)
    val = _ler("results/validacao/metricas.json")
    cli = _ler("results/climatologia/climatologia_FCTE_Gama_2025.json")
    g, p50, mm, pe = (val["simulador_gfs"], val["simulador_gfs_vento_ate_50hPa"],
                      val["vento_medio_mensal_era5"], val["persistencia_deriva_media"])
    ganho = 100 * (1 - g["mediana_km"] / pe["mediana_km"])
    linhas_mes = ""
    for mes, e in cli["vento_diario"].items():
        em = cli["vento_medio_mensal"][mes]
        top = max(e["prob_setor_pct"], key=e["prob_setor_pct"].get)
        linhas_mes += (f"<tr><td>{mes}</td><td>{e['distancia_mediana_km']:.0f}</td><td>{e['distancia_p90_km']:.0f}</td>"
                       f"<td>{top} ({e['prob_setor_pct'][top]:.0f}%)</td><td>{e['pct_ate_30km']:.0f}%</td>"
                       f"<td>{e['raio_dispersao_r90_km']:.0f}</td><td>{em['raio_dispersao_r90_km']:.0f}</td></tr>")
    r_d = sum(e["raio_dispersao_r90_km"] for e in cli["vento_diario"].values()) / len(cli["vento_diario"])
    r_m = sum(e["raio_dispersao_r90_km"] for e in cli["vento_medio_mensal"].values()) / len(cli["vento_medio_mensal"])
    b = cli["balao"]
    html = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>StratoBSB — onde o balão estratosférico vai cair?</title><meta name="description" content="Previsão de trajetória e de zonas de pouso de balões estratosféricos no DF com física, ERA5, GFS e radiossondas reais.">
<style>{CSS}</style></head><body>
<header class="hero"><div class="wrap">
<div class="meta">Future Tech Leaders Brasil 2026 · Space Tech Bootcamp · PNUD · AEB</div>
<h1>StratoBSB</h1>
<p class="sub">Onde o balão estratosférico vai cair? Previsão de trajetória e de zonas de pouso para lançamentos no Distrito Federal, com física de voo, dados de Observação da Terra e radiossondas reais de Brasília.</p>
<div class="meta">Liz Stella Cunha Bernardes Monteiro · Engenharia Aeroespacial, UnB · Distrito Espacial (LASE/UnB + AEB)</div>
<a class="btn" href="#previsao">Previsão dos próximos lançamentos</a><a class="btn alt" href="slides/">Slides</a><a class="btn alt" href="{REPO}">Código no GitHub</a>
</div></header>
<nav><div class="wrap"><a href="#problema">Problema</a><a href="#ods">ODS</a><a href="#dados">Dados</a><a href="#metodo">Método</a><a href="#validacao">Validação</a><a href="#mapas">Mapas mensais</a><a href="#previsao">Previsão</a><a href="#limites">Limitações</a><a href="#codigo">Reproduzir</a></div></nav>

<section id="problema"><div class="kicker">1 · O problema</div><h2>Um balão sobe a 30 km e o vento decide onde ele cai</h2>
<p>O <b>Distrito Espacial</b> lança balões estratosféricos com experimentos de estudantes e escolas do DF. Entre a subida, o estouro perto de 30 km e a descida de paraquedas, a carga viaja dezenas de quilômetros levada por ventos que mudam de direção com a altitude. Saber <b>antes</b> onde ela vai pousar é questão de <b>segurança</b> (cidades, lagos, aeródromos e o espaço aéreo de Brasília), de <b>recuperação</b> da carga e de <b>planejamento</b> da autorização junto ao DECEA.</p>
<p><b>Objetivo:</b> um simulador físico de voo alimentado por ventos de reanálise e de previsão, <b>validado com voos reais</b>, que gera (1) o pouso provável de um lançamento específico, (2) mapas mensais de onde os balões tendem a cair e (3) uma previsão atualizada automaticamente todos os dias.</p></section>

<section id="ods"><div class="kicker">2 · Objetivos de Desenvolvimento Sustentável</div><h2>Por que isso importa</h2>
<div class="ods"><span>ODS 9 · Indústria, inovação e infraestrutura</span><span>ODS 4 · Educação de qualidade</span><span>ODS 11 · Cidades e comunidades sustentáveis</span><span>ODS 17 · Parcerias</span></div>
<div class="grid"><div class="card"><b>ODS 9</b><br>Ferramenta aberta para missões de balão, a porta de entrada mais barata para a capacidade espacial nacional.</div>
<div class="card"><b>ODS 4</b><br>Apoia o Distrito Espacial, que leva experimentos de estudantes e escolas do DF à estratosfera.</div>
<div class="card"><b>ODS 11</b><br>Escolher janelas de lançamento que evitam pousos em áreas urbanas, água e perto do Aeroporto de Brasília.</div>
<div class="card"><b>ODS 17</b><br>Dados abertos (SondeHub, Copernicus, NOAA) e parceria UnB, AEB e PNUD.</div></div></section>

<section id="dados"><div class="kicker">3 · Dados</div><h2>Tecnologias espaciais e dados abertos</h2>
<table><tr><th>Dado</th><th>O que traz</th><th>Fonte e formato</th><th>Licença</th></tr>
<tr><td><b>Radiossondas de Brasília</b></td><td>{val['voos_validados']} voos reais com trajetória GNSS a cada segundo (lançados do Aeroporto de Brasília, ~11h30 e ~23h30 UTC)</td><td>Rede SondeHub (API pública), JSON</td><td>CC BY-SA 2.0</td></tr>
<tr><td><b>ERA5</b> (Copernicus/ECMWF)</td><td>Vento u e v em 37 níveis de pressão (1000 a 1 hPa), grade de 0,25°, todos os dias de 2025 às 12 UTC</td><td>ARCO-ERA5 (Google Cloud), Zarr</td><td>Licença Copernicus</td></tr>
<tr><td><b>GFS</b> (NOAA)</td><td>Análises (validação) e previsões até 72 h (previsão operacional), vento e altura geopotencial até 0,01 hPa</td><td>NOAA Open Data (AWS), GRIB2</td><td>Domínio público</td></tr></table>
<p>O vento vem em componentes <b>u</b> (leste) e <b>v</b> (norte). A velocidade é √(u²+v²) e a direção meteorológica é (270° − atan2(v,u)) mod 360. O simulador usa u e v diretamente.</p></section>

<section id="metodo"><div class="kicker">4 · Metodologia</div><h2>Como o StratoBSB funciona</h2>
<div class="flow"><div><b>1. Dados</b><br>voos GNSS + vento ERA5/GFS</div><div><b>2. Limpeza</b><br>duplicatas, saltos, recorte antes do lançamento e depois do pouso</div><div><b>3. Física do voo</b><br>subida, estouro, descida; RK4</div><div><b>4. Validação</b><br>pouso previsto × observado</div><div><b>5. Monte Carlo</b><br>incerteza do balão e do vento</div><div><b>6. Produtos</b><br>mapas mensais, previsão diária automática</div></div>
<div class="eq">Horizontal: o balão acompanha o vento · dλ/dt = u / ((R+h) cos φ), dφ/dt = v / (R+h)<br>Subida: taxa constante · Estouro: altitude-alvo · Descida: w(h) = w₀ √(ρ₀/ρ(h)) com ρ da atmosfera padrão<br>Integração Runge-Kutta de 4ª ordem com passo de 10 s; vento interpolado em latitude, longitude e altitude</div>
<p>Os parâmetros de cada voo real (taxa de subida, altitude de estouro, w₀) são medidos na própria telemetria. Para os mapas do Distrito Espacial usamos um balão educacional típico: subida {b['subida_media']} ± {b['subida_dp']} m/s, estouro {b['estouro_medio']/1000:.0f} ± {br(b['estouro_dp']/1000)} km, descida w₀ = {b['w0_medio']} ± {b['w0_dp']} m/s, mais ruído de {b['ruido_vento_ms']} m/s no vento. O código tem testes automáticos (vento nulo → pousa no lançamento; vento constante → deslocamento = vento × tempo; convergência do passo; conversões u/v).</p></section>

<section id="validacao"><div class="kicker">5 · Resultado 1</div><h2>O simulador acerta o pouso de radiossondas reais</h2>
<div class="grid"><div class="card"><div class="num">{br(g['mediana_km'])} <small>km</small></div>erro mediano do pouso previsto ({g['n']} voos)</div>
<div class="card"><div class="num">{val['deriva_observada_mediana_km']:.0f} <small>km</small></div>deriva mediana observada</div>
<div class="card"><div class="num">{ganho:.0f}%</div>menos erro que a persistência ({br(pe['mediana_km'])} km)</div>
<div class="card"><div class="num">{mm['mediana_km']:.0f} <small>km</small></div>erro se usarmos o vento médio do mês</div></div>
<figure><img src="figuras/validacao_mapa.png" alt="Trajetórias observadas e simuladas"><figcaption>Trajetórias reais (cinza) e simuladas (tracejado laranja) de {g['n']} radiossondas lançadas do Aeroporto de Brasília entre {val['periodo'][0][:10]} e {val['periodo'][1][:10]}, com o vento da análise GFS mais próxima (00 ou 12 UTC).</figcaption></figure>
<figure><img src="figuras/validacao_erros.png" alt="Erro de pouso por método"><figcaption>Comparação de abordagens. Cortar o vento acima de 50 hPa (~20 km) aumenta o erro mediano de {br(g['mediana_km'])} para {br(p50['mediana_km'])} km: a estratosfera importa. O vento médio mensal (ERA5, mesmo mês do ano anterior) erra {mm['mediana_km']:.0f} km, pior até que a persistência, porque o regime de ventos da estratosfera muda de um ano para outro.</figcaption></figure>
<table><tr><th>Abordagem</th><th>Erro mediano</th><th>Erro médio</th><th>P90</th></tr>
<tr><td>Simulador + vento GFS do dia (todos os níveis)</td><td><b>{br(g['mediana_km'])} km</b></td><td>{br(g['media_km'])} km</td><td>{br(g['p90_km'])} km</td></tr>
<tr><td>Simulador + vento só até 50 hPa</td><td>{br(p50['mediana_km'])} km</td><td>{br(p50['media_km'])} km</td><td>{br(p50['p90_km'])} km</td></tr>
<tr><td>Persistência (deriva média dos outros voos)</td><td>{br(pe['mediana_km'])} km</td><td>{br(pe['media_km'])} km</td><td>{br(pe['p90_km'])} km</td></tr>
<tr><td>Simulador + vento médio mensal ERA5</td><td>{br(mm['mediana_km'])} km</td><td>{br(mm['media_km'])} km</td><td>{br(mm['p90_km'])} km</td></tr></table></section>

<section id="mapas"><div class="kicker">6 · Resultado 2</div><h2>Onde um balão da FCTE tende a cair, mês a mês</h2>
<p>Para cada dia de 2025 simulamos {cli['simulacoes_por_dia']} lançamentos às 12 UTC (9h de Brasília) a partir da UnB/FCTE Gama com o vento ERA5 do dia: {sum(e['n'] for e in cli['vento_diario'].values()):,} trajetórias no total.</p>
<figure><img src="figuras/climatologia_mensal.png" alt="Climatologia mensal de pouso"></figure>
<figure><img src="figuras/diario_vs_mensal.png" alt="Diário vs mensal"><figcaption>Com o vento diário, 90% dos pousos ficam num raio médio de {r_d:.0f} km em torno do ponto central; com o vento médio do mês, só {r_m:.0f} km. O vento médio esconde a variabilidade e daria uma falsa sensação de precisão.</figcaption></figure>
<figure><img src="figuras/perfil_vento.png" alt="Perfil de vento"><figcaption>Por que a direção muda ao longo do ano: ventos de oeste na alta troposfera e ventos de leste na estratosfera, com intensidade sazonal.</figcaption></figure>
<table><tr><th>Mês</th><th>Distância mediana (km)</th><th>P90 (km)</th><th>Setor mais provável</th><th>Pousos até 30 km</th><th>R90 diário (km)</th><th>R90 com vento médio (km)</th></tr>{linhas_mes}</table>
<iframe src="mapa.html" title="Mapa interativo"></iframe><p style="font-size:.9rem;color:#5f6672">Mapa interativo: escolha o mês nas camadas; veja também os pousos observados × previstos da validação e o raio de 5 km do Aeroporto de Brasília.</p></section>

<section id="previsao"><div class="kicker">7 · Produto operacional</div><h2>Previsão dos próximos lançamentos (atualizada todo dia)</h2>
<p>Todos os dias, um workflow do GitHub Actions baixa a previsão mais recente do GFS (NOAA), roda 300 simulações para um lançamento da FCTE às 9h dos próximos três dias e republica esta página. Sem servidor, sem chave de API.</p>
<iframe src="previsao.html" title="Previsão" style="height:620px"></iframe></section>

<section id="limites"><div class="kicker">8 · Conclusão e limitações</div><h2>O que o projeto mostra e o que ainda falta</h2>
<ul><li><b>Conclusão:</b> um simulador físico simples, com vento do dia em todos os níveis até a estratosfera, previu o pouso de {g['n']} radiossondas reais com erro mediano de {br(g['mediana_km'])} km para derivas de ~{val['deriva_observada_mediana_km']:.0f} km. Médias mensais e "regras de dedo" erram 3 a 5 vezes mais.</li>
<li><b>Validação curta:</b> o arquivo histórico do SondeHub deixou de aceitar acesso público; a API só oferece os voos dos últimos dias. Por isso a validação tem {g['n']} voos (uma semana). O próximo passo é ampliar para anos de voos e treinar a correção do erro por aprendizado de máquina, como proposto.</li>
<li><b>Simplificações:</b> altitude dos níveis do ERA5 pela atmosfera padrão; terreno com altitude constante (~1.050 m); parâmetros do balão educacional assumidos (a ajustar com os voos do LASE).</li>
<li><b>Radiossonda × balão do Distrito Espacial:</b> massa, balão e paraquedas diferentes. A validação mostra que a física funciona; os mapas usam os parâmetros do balão educacional.</li>
<li><b>Próximos passos:</b> dados dos voos do Distrito Espacial; camadas de risco (população, água, aeródromos) e recuperabilidade (distância a estradas); correção por ML com intervalos calibrados; interface para escolher data, hora e local de lançamento.</li></ul>
<p class="aviso">{DISCLAIMER}</p></section>

<section id="codigo"><div class="kicker">9 · Reprodutibilidade</div><h2>Código aberto e automação</h2>
<p>Repositório: <a href="{REPO}">{REPO}</a> (licença MIT). Ambiente com <code>uv</code>; testes e lint rodam no GitHub Actions a cada push; o site é publicado pelo GitHub Pages; a previsão é recalculada diariamente por um workflow agendado.</p>
<pre style="background:#f6f7f9;padding:12px;border-radius:8px;overflow:auto">git clone {REPO} && cd strato-bsb
uv sync
uv run python -m strato_bsb.dados sondehub     # voos recentes de Brasília
uv run python -m strato_bsb.dados gfs          # análises GFS para a validação
uv run python -m strato_bsb.dados era5 2025    # vento ERA5 diário (12 UTC)
uv run python -m strato_bsb.voos && uv run python -m strato_bsb.validacao
uv run python -m strato_bsb.climatologia && uv run python -m strato_bsb.graficos
uv run python -m strato_bsb.previsao && uv run python -m strato_bsb.site</pre>
<p><b>Referências:</b> Sóbester, A. et al. (2014), High-altitude gas balloon trajectory prediction: a Monte Carlo model, <i>AIAA Journal</i> 52(4); Hersbach, H. et al. (2020), The ERA5 global reanalysis, <i>Q. J. R. Meteorol. Soc.</i> 146; Carver, R. W. &amp; Merose, A. (2023), ARCO-ERA5: an analysis-ready cloud-optimized reanalysis dataset; NOAA GFS; SondeHub (sondehub.org) e o preditor Tawhiri/CUSF, a referência de preditores de balão baseados em previsão determinística.</p>
<p><b>Atribuições:</b> contém dados modificados do Copernicus Climate Change Service (ERA5); telemetria SondeHub sob CC BY-SA 2.0; GFS/NOAA; mapas base © OpenStreetMap contributors.</p></section>
<footer>StratoBSB · Liz Stella Cunha Bernardes Monteiro · FTL Brasil 2026 · página gerada em {dt.datetime.now(dt.UTC):%d/%m/%Y %H:%M} UTC</footer>
</body></html>"""
    (SITE / "index.html").write_text(html, encoding="utf-8")
    gerar_previsao()


def gerar_previsao():
    import folium

    p = RAIZ / "results" / "previsao" / "ultima.json"
    if not p.exists():
        return
    j = json.loads(p.read_text())
    s = j["sitio"]
    mp = folium.Map(location=[s["lat"], s["lon"]], zoom_start=8, tiles="OpenStreetMap", control_scale=True)
    cores = ["#1B3A6B", "#E07A1F", "#2E7D5B"]
    linhas = ""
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
        linhas += (f"<tr><td style='color:{c};font-weight:700'>{local}</td><td>{prev['distancia_mediana_km']:.0f} km</td>"
                   f"<td>{prev['direcao_media_graus']:.0f}°</td><td>{prev['horas_previsao']} h</td></tr>")
    folium.Marker([s["lat"], s["lon"]], tooltip="Lançamento: UnB/FCTE Gama", icon=folium.Icon(color="darkblue", icon="star")).add_to(mp)
    folium.Circle([-15.8711, -47.9186], radius=5000, color="#B23A3A", fill=True, fill_opacity=0.08, tooltip="SBBR (5 km)").add_to(mp)
    folium.LayerControl(collapsed=False).add_to(mp)
    mapa = mp.get_root().render()
    (SITE / "previsao_mapa.html").write_text(mapa, encoding="utf-8")
    ger = dt.datetime.fromisoformat(j["gerado_em_utc"]).strftime("%d/%m/%Y %H:%M UTC")
    html = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>StratoBSB · previsão</title>
<style>body{{font-family:Segoe UI,Roboto,Arial,sans-serif;margin:0;color:#1d2330}}.top{{padding:10px 14px;font-size:.9rem}}
table{{border-collapse:collapse;font-size:.9rem}}td,th{{padding:4px 10px;border-bottom:1px solid #e3e6eb;text-align:left}}iframe{{width:100%;height:470px;border:0}}</style></head>
<body><div class="top"><b>Ciclo GFS:</b> {j['previsoes'][0]['ciclo_gfs'][:16].replace('T',' ')} UTC · <b>atualizado:</b> {ger} · 300 simulações por lançamento
<table><tr><th>Lançamento (FCTE)</th><th>Distância mediana</th><th>Direção do pouso</th><th>Antecedência</th></tr>{linhas}</table></div>
<iframe src="previsao_mapa.html"></iframe></body></html>"""
    (SITE / "previsao.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    gerar()
