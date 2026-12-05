"""Figuras do projeto (PNG em results/figuras) e mapa interativo (site/mapa.html)."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .climatologia import SITIO_PADRAO, SITIOS

RAIZ = Path(__file__).resolve().parents[2]
FIG = RAIZ / "results" / "figuras"
SITIO = SITIOS[SITIO_PADRAO]
PADRAO = SITIO_PADRAO
SITE_MAPAS = RAIZ / "relatorio" / "mapas"
AZUL, LARANJA, CINZA, VERDE, VERMELHO = "#1B3A6B", "#E07A1F", "#8A8F98", "#2E7D5B", "#B23A3A"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "figure.dpi": 130, "savefig.bbox": "tight"})


def _km(lat, lon, lat0, lon0):
    return (np.asarray(lon) - lon0) * 111.32 * np.cos(np.radians(lat0)), (np.asarray(lat) - lat0) * 110.57


def _clim_mais_recente():
    """Climatologia multianual se existir; senão a de 2025."""
    d = RAIZ / "results" / "climatologia"
    js = sorted(d.glob(f"climatologia_{PADRAO}_*_*.json"))
    if js:
        a = js[-1].stem.split("_")[-2:]
        return json.loads(js[-1].read_text()), pd.read_parquet(d / f"pousos_{PADRAO}_{a[0]}_{a[1]}.parquet")
    return (json.loads((d / f"climatologia_{PADRAO}_2025.json").read_text()), pd.read_parquet(d / f"pousos_{PADRAO}_2025.parquet"))


def fig_validacao():
    v = pd.read_csv(RAIZ / "results" / "validacao" / "validacao_voos.csv")
    trilhas = json.loads((RAIZ / "results" / "validacao" / "trilhas_simuladas.json").read_text())
    lat0, lon0 = -15.86, -47.90
    fig, ax = plt.subplots(figsize=(7.2, 7.2))
    for s in v["serial"]:
        tel = pd.read_parquet(RAIZ / "data" / "processado" / "telemetria" / f"{s}.parquet")
        x, y = _km(tel["lat"], tel["lon"], lat0, lon0)
        ax.plot(x, y, color=CINZA, lw=0.8, alpha=0.7)
        tr = np.array(trilhas[s])
        xs, ys = _km(tr[:, 0], tr[:, 1], lat0, lon0)
        ax.plot(xs, ys, color=LARANJA, lw=0.9, alpha=0.8, ls="--")
    xo, yo = _km(v["pouso_obs_lat"], v["pouso_obs_lon"], lat0, lon0)
    xp, yp = _km(v["pouso_sim_lat"], v["pouso_sim_lon"], lat0, lon0)
    for a, b, c, d in zip(xo, yo, xp, yp):
        ax.plot([a, c], [b, d], color=VERMELHO, lw=0.8, alpha=0.6)
    ax.scatter(xo, yo, s=36, color=AZUL, zorder=5, label="pouso observado (GNSS)")
    ax.scatter(xp, yp, s=36, color=LARANJA, marker="^", zorder=5, label="pouso previsto (simulador)")
    ax.scatter([0], [0], s=120, marker="*", color="k", zorder=6, label="lançamento (Aeroporto de Brasília)")
    ax.plot([], [], color=CINZA, label="trajetória observada")
    ax.plot([], [], color=LARANJA, ls="--", label="trajetória simulada")
    ax.set_aspect("equal")
    ax.set_xlabel("leste (km)")
    ax.set_ylabel("norte (km)")
    ax.set_title(f"{len(v)} radiossondas reais × simulador (vento GFS)")
    ax.legend(loc="lower left", fontsize=9, frameon=False)
    ax.grid(alpha=0.25)
    fig.savefig(FIG / "validacao_mapa.png")
    plt.close(fig)

    m = json.loads((RAIZ / "results" / "validacao" / "metricas.json").read_text())
    nomes = ["Simulador\nvento GFS\ncompleto", "Simulador\nvento só até\n50 hPa", "Persistência\n(deriva média)", "Simulador\nvento médio\nmensal (ERA5)"]
    chaves = ["erro_gfs_km", "erro_gfs_ate50hpa_km", "erro_persistencia_km", "erro_media_mensal_km"]
    cores = [AZUL, "#5B7DB1", CINZA, LARANJA]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    dados = [v[c].dropna() for c in chaves]
    bp = ax.boxplot(dados, patch_artist=True, widths=0.55, medianprops={"color": "k"})
    for patch, c in zip(bp["boxes"], cores):
        patch.set_facecolor(c)
        patch.set_alpha(0.85)
    for i, d in enumerate(dados, 1):
        ax.scatter(np.random.default_rng(i).normal(i, 0.05, len(d)), d, s=12, color="k", alpha=0.5, zorder=3)
        ax.text(i + 0.31, d.median(), f"{br(round(float(d.median()), 1))} km", va="center", ha="left", fontsize=10, fontweight="bold")
    ax.set_xticks(range(1, 5), nomes)
    ax.set_ylabel("erro no ponto de pouso (km)")
    ax.set_title(f"Erro de pouso: deriva observada mediana = {m['deriva_observada_mediana_km']:.0f} km")
    ax.grid(axis="y", alpha=0.25)
    fig.savefig(FIG / "validacao_erros.png")
    plt.close(fig)


def fig_climatologia():
    j25 = json.loads((RAIZ / "results" / "climatologia" / f"climatologia_{PADRAO}_2025.json").read_text())
    j, df = _clim_mais_recente()
    s = j["sitio"]
    anos = j.get("anos", [2025, 2025])
    fig, axs = plt.subplots(3, 4, figsize=(12, 9.4), sharex=True, sharey=True)
    lim = 90
    for mes, ax in zip(range(1, 13), axs.flat):
        m = df[df["mes"] == mes]
        x, y = _km(m["lat"], m["lon"], s["lat"], s["lon"])
        ax.hexbin(x, y, gridsize=28, extent=(-lim, lim, -lim, lim), cmap="Blues", mincnt=1, bins="log")
        for r in (30, 60):
            t = np.linspace(0, 2 * np.pi, 100)
            ax.plot(r * np.cos(t), r * np.sin(t), color=CINZA, lw=0.6, ls=":")
        ax.scatter([0], [0], marker="*", s=60, color="k")
        e = j["vento_diario"][MESES[mes - 1]]
        ax.set_title(f"{MESES[mes - 1]}  ·  mediana {e['distancia_mediana_km']:.0f} km", fontsize=10)
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal")
    for ax in axs[-1]:
        ax.set_xlabel("leste (km)")
    for ax in axs[:, 0]:
        ax.set_ylabel("norte (km)")
    periodo = f"{anos[0]}–{anos[1]}" if anos[0] != anos[1] else f"{anos[0]}"
    fig.suptitle(f"Onde cai um balão lançado da {SITIO['nome']} às 9h — ERA5 {periodo}, {j.get('simulacoes_por_dia', 40)} simulações por dia\n"
                 "cor: densidade de pousos (escala log)   ·   círculos: 30 e 60 km",
                 fontsize=12, fontweight="bold")
    fig.savefig(FIG / "climatologia_mensal.png")
    plt.close(fig)

    meses = [m for m in MESES if m in j25["vento_diario"]]
    r_d = [j25["vento_diario"][m]["raio_dispersao_r90_km"] for m in meses]
    r_m = [j25["vento_medio_mensal"][m]["raio_dispersao_r90_km"] for m in meses]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    xx = np.arange(len(meses))
    ax.bar(xx - 0.2, r_d, 0.4, color=AZUL, label="vento diário (12 UTC)")
    ax.bar(xx + 0.2, r_m, 0.4, color=LARANJA, label="vento médio mensal")
    ax.set_xticks(xx, meses)
    ax.set_ylabel("raio que contém 90% dos pousos (km)")
    ax.set_title("O vento médio mensal esconde a dispersão real dos pousos (ERA5 2025)")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.savefig(FIG / "diario_vs_mensal.png")
    plt.close(fig)

    g = pd.read_csv(RAIZ / "results" / "climatologia" / "perfil_vento_mensal.csv")
    g = g[g["alt_km"] <= 36]
    piv = g.pivot(index="alt_km", columns="mes", values="u")
    fig, ax = plt.subplots(figsize=(8, 5))
    vmax = np.nanmax(np.abs(piv.values))
    im = ax.pcolormesh(piv.columns, piv.index, piv.values, cmap="RdBu_r", vmin=-vmax, vmax=vmax, shading="nearest")
    gv = g.pivot(index="alt_km", columns="mes", values="v")
    sel = piv.index[::3]
    ax.quiver(np.repeat(piv.columns.values[None, :], len(sel), 0), np.repeat(sel.values[:, None], 12, 1),
              piv.loc[sel].values, gv.loc[sel].values, scale=250, width=0.003)
    ax.set_xticks(range(1, 13), MESES)
    ax.set_ylabel("altitude (km)")
    ax.set_title(f"Vento médio sobre o local de lançamento (ERA5 {periodo}, 12 UTC)\ncor = componente leste-oeste u (m/s); setas = direção para onde sopra")
    fig.colorbar(im, ax=ax, label="u (m/s)  ·  vermelho: de oeste  ·  azul: de leste")
    fig.savefig(FIG / "perfil_vento.png")
    plt.close(fig)


def mapa_interativo():
    import folium
    from folium.plugins import HeatMap

    j, df = _clim_mais_recente()
    s = j["sitio"]
    v = pd.read_csv(RAIZ / "results" / "validacao" / "validacao_voos.csv")
    mp = folium.Map(location=[s["lat"], s["lon"]], zoom_start=8, tiles="OpenStreetMap", control_scale=True)
    for mes in range(1, 13):
        m = df[df["mes"] == mes].sample(min(1200, (df["mes"] == mes).sum()), random_state=0)
        fg = folium.FeatureGroup(name=f"Pousos prováveis — {MESES[mes - 1]}", show=(mes == 12))
        HeatMap(m[["lat", "lon"]].values.tolist(), radius=9, blur=12, min_opacity=0.25).add_to(fg)
        fg.add_to(mp)
    fv = folium.FeatureGroup(name="Validação: radiossondas reais (nov–dez/2026)", show=False)
    for _, r in v.iterrows():
        folium.CircleMarker([r["pouso_obs_lat"], r["pouso_obs_lon"]], radius=5, color=AZUL, fill=True,
                            popup=f"{r['serial']}<br>pouso observado<br>erro do simulador: {r['erro_gfs_km']:.1f} km").add_to(fv)
        folium.CircleMarker([r["pouso_sim_lat"], r["pouso_sim_lon"]], radius=4, color=LARANJA, fill=True,
                            popup=f"{r['serial']}<br>pouso previsto").add_to(fv)
        folium.PolyLine([[r["pouso_obs_lat"], r["pouso_obs_lon"]], [r["pouso_sim_lat"], r["pouso_sim_lon"]]],
                        color=VERMELHO, weight=1).add_to(fv)
    fv.add_to(mp)
    fa = folium.FeatureGroup(name="Aeroporto de Brasília (SBBR) — raio de 5 km", show=True)
    folium.Circle([-15.8711, -47.9186], radius=5000, color=VERMELHO, fill=True, fill_opacity=0.08,
                  popup="SBBR: evitar pousos/derivas sobre a área do aeródromo").add_to(fa)
    fa.add_to(mp)
    folium.Marker([s["lat"], s["lon"]], tooltip=f"Lançamento: {SITIO['nome']}",
                  icon=folium.Icon(color="darkblue", icon="star")).add_to(mp)
    for r in (30, 60):
        folium.Circle([s["lat"], s["lon"]], radius=r * 1000, color=CINZA, weight=1, fill=False,
                      tooltip=f"{r} km do lançamento").add_to(mp)
    folium.LayerControl(collapsed=False).add_to(mp)
    SITE_MAPAS.mkdir(parents=True, exist_ok=True)
    mp.save(SITE_MAPAS / "mapa.html")


def rodar():
    FIG.mkdir(parents=True, exist_ok=True)
    fig_validacao()
    fig_climatologia()
    fig_previsao()
    mapa_interativo()
    for f in (fig_validacao_brasil, fig_vento_camadas, fig_antecedencia, fig_calibracao, fig_ml,
              fig_serie_qbo, fig_risco, mapa_risco_h3, mapa_brasil):
        try:
            f()
        except FileNotFoundError as e:
            print("pulando", f.__name__, e)



def fig_previsao():
    p = RAIZ / "results" / "previsao" / "ultima.json"
    if not p.exists():
        return
    j = json.loads(p.read_text())
    s = j["sitio"]
    cores = [AZUL, LARANJA, VERDE]
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    import datetime as _dt
    for k, prev in enumerate(j["previsoes"]):
        c = cores[k % 3]
        t = _dt.datetime.fromisoformat(prev["lancamento_utc"].replace("Z", "")) - _dt.timedelta(hours=3)
        pts = np.array(prev["pousos_amostra"])
        x, y = _km(pts[:, 1], pts[:, 0], s["lat"], s["lon"])
        ax.scatter(x, y, s=5, color=c, alpha=0.35)
        for nome, ls in (("elipse50", "-"), ("elipse90", "--")):
            e = np.array(prev[nome])
            ex, ey = _km(e[:, 1], e[:, 0], s["lat"], s["lon"])
            ax.plot(ex, ey, color=c, ls=ls, lw=1.6)
        ax.plot([], [], color=c, lw=2, label=f"{t:%d/%m} 9h: ~{prev['distancia_mediana_km']:.0f} km")
    ax.scatter([0], [0], marker="*", s=160, color="k", zorder=5, label=SITIO["nome"])
    ax.set_aspect("equal")
    ax.grid(alpha=0.25)
    ax.set_xlabel("leste (km)")
    ax.set_ylabel("norte (km)")
    ger = _dt.datetime.fromisoformat(j["gerado_em_utc"]).strftime("%d/%m/%Y")
    ax.set_title(f"Previsão para os próximos lançamentos (GFS de {ger})\nlinha cheia: 50% dos pousos · tracejada: 90%")
    ax.legend(frameon=False, fontsize=9, loc="best")
    fig.savefig(FIG / "previsao.png")
    plt.close(fig)


# ----------------------------------------------------------------------------- figuras da revisão (dez/2026)
def fig_validacao_brasil():
    d = pd.read_csv(RAIZ / "results" / "validacao_brasil" / "validacao_voos.csv")
    m = json.loads((RAIZ / "results" / "validacao_brasil" / "metricas.json").read_text())
    ordem = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul", "Exterior"]
    ordem = [r for r in ordem if r in d["regiao"].unique()]
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axs[0]
    cores = {"Norte": VERDE, "Nordeste": LARANJA, "Centro-Oeste": VERMELHO, "Sudeste": AZUL, "Sul": "#6A4C93", "Exterior": CINZA}
    for r in ordem:
        g = d[d["regiao"] == r]
        ax.scatter(g["deriva_obs_km"], g["erro_km"], s=22, color=cores[r], alpha=0.8, label=f"{r} ({len(g)})")
    xx = np.linspace(0, d["deriva_obs_km"].max() * 1.05, 10)
    for f, ls in ((0.1, ":"), (0.2, "--")):
        ax.plot(xx, f * xx, color="k", lw=0.8, ls=ls)
        ax.text(xx[-1], f * xx[-1], f" {int(f * 100)}% da deriva", fontsize=8, va="center")
    ax.set_xlabel("deriva observada até o último ponto (km)")
    ax.set_ylabel("erro do simulador (km)")
    ax.set_title(f"{m['voos_validados']} voos, {m['sitios']} sítios: erro × deriva")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.grid(alpha=0.25)
    ax = axs[1]
    dados = [d.loc[d["regiao"] == r, "erro_km"] for r in ordem]
    bp = ax.boxplot(dados, patch_artist=True, widths=0.55, medianprops={"color": "k"})
    for patch, r in zip(bp["boxes"], ordem):
        patch.set_facecolor(cores[r])
        patch.set_alpha(0.8)
    ax.axhline(m["persistencia_por_sitio"]["mediana_km"], color=CINZA, ls="--", lw=1)
    ax.text(len(ordem) + 0.45, m["persistencia_por_sitio"]["mediana_km"], "persistência\n(mediana)", fontsize=8, va="center")
    ax.set_xticks(range(1, len(ordem) + 1), ordem, rotation=20)
    ax.set_ylabel("erro do simulador (km)")
    ax.set_title(f"Erro mediano {br(m['simulador_gfs']['mediana_km'])} km × persistência {br(m['persistencia_por_sitio']['mediana_km'])} km")
    ax.grid(axis="y", alpha=0.25)
    fig.savefig(FIG / "validacao_brasil.png")
    plt.close(fig)


def fig_vento_camadas():
    """RMSE do vento do modelo × sonda por altitude, para as três comparações feitas no projeto."""
    fig, ax = plt.subplots(figsize=(6.4, 6.2))
    vb = json.loads((RAIZ / "results" / "validacao_brasil" / "metricas.json").read_text())["vento_gfs_vs_sonda_por_camada"]
    z = [int(k.split("-")[0]) + 1 for k in vb]
    ax.plot([v["rmse_vetorial"] for v in vb.values()], z, "-o", color=AZUL, ms=4, label="GFS análise × SondeHub (Brasil)")
    ax.plot([v["vel_obs"] for v in vb.values()], z, ":", color=CINZA, label="velocidade média do vento (SondeHub)")
    for fonte, cor, nome in (("gfs", LARANJA, "GFS 48 h × IGRA Brasília"), ("era5", VERDE, "ERA5 × IGRA Brasília")):
        p = RAIZ / "results" / "ml" / fonte / "metricas.json"
        if not p.exists():
            continue
        mm = json.loads(p.read_text())
        cam = mm["rmse_por_camada_teste"]
        zz = [int(k.split("-")[0]) + 1.5 for k in cam]
        ax.plot([v["cru"] for v in cam.values()], zz, "-s", color=cor, ms=4, label=f"{nome} (cru)")
        esc = mm["modelo_escolhido_pela_cv"]
        ax.plot([v[esc] for v in cam.values()], zz, "--", color=cor, lw=1.2, label=f"{nome} (corrigido: {esc})")
    ax.set_xlabel("erro do vento (RMSE vetorial, m/s)")
    ax.set_ylabel("altitude (km)")
    ax.set_title("Onde o vento do modelo erra")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.grid(alpha=0.25)
    fig.savefig(FIG / "vento_camadas.png")
    plt.close(fig)


def fig_antecedencia():
    d = pd.read_csv(RAIZ / "results" / "validacao" / "erro_antecedencia.csv")
    j = json.loads((RAIZ / "results" / "validacao" / "antecedencia.json").read_text())
    leads = sorted(d["lead_h"].unique())
    fig, ax = plt.subplots(figsize=(8, 4.4))
    dados = [d.loc[d["lead_h"] == L, "erro_km"] for L in leads]
    bp = ax.boxplot(dados, patch_artist=True, widths=0.55, medianprops={"color": "k"})
    for patch in bp["boxes"]:
        patch.set_facecolor(AZUL)
        patch.set_alpha(0.75)
    for i, L in enumerate(leads, 1):
        e = j[str(int(L))]
        ax.text(i, max(dados[i - 1]) + 1.5, f"{br(e['mediana_km'])} km\nσ={br(e['ruido_calibrado_ms'])}", ha="center", fontsize=8)
    ax.set_xticks(range(1, len(leads) + 1), ["análise" if L == 0 else f"{int(L // 24)} dia{'s' if L > 24 else ''}" for L in leads])
    ax.set_xlabel("antecedência da previsão de vento (GFS)")
    ax.set_ylabel("erro no ponto de pouso (km)")
    ax.set_title("Quanto antes se prevê, maior o erro (19 voos de Brasília)\nσ = ruído de vento que calibra as regiões de 50/90%")
    ax.set_ylim(0, max(max(x) for x in dados) + 8)
    ax.grid(axis="y", alpha=0.25)
    fig.savefig(FIG / "antecedencia.png")
    plt.close(fig)


def fig_calibracao():
    m = json.loads((RAIZ / "results" / "validacao_brasil" / "metricas.json").read_text())
    cal = m["calibracao_ruido_vento"]
    s = [float(k) for k in cal]
    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.plot(s, [v["cobertura50"] * 100 for v in cal.values()], "-o", color=AZUL, label="região de 50%")
    ax.plot(s, [v["cobertura90"] * 100 for v in cal.values()], "-o", color=LARANJA, label="região de 90%")
    ax.axhline(50, color=AZUL, ls=":", lw=1)
    ax.axhline(90, color=LARANJA, ls=":", lw=1)
    ax.set_xlabel("ruído de vento no Monte Carlo, σ (m/s)")
    ax.set_ylabel("% dos voos reais dentro da região")
    ax.set_title(f"Calibração da incerteza ({m['voos_validados']} voos, vento de análise)")
    ax.legend(frameon=False)
    ax.grid(alpha=0.25)
    fig.savefig(FIG / "calibracao.png")
    plt.close(fig)


def fig_ml():
    fontes = [f for f in ("gfs", "era5") if (RAIZ / "results" / "ml" / f / "metricas.json").exists()]
    if not fontes:
        return
    fig, axs = plt.subplots(1, len(fontes), figsize=(5.6 * len(fontes), 4.2), squeeze=False)
    for ax, f in zip(axs[0], fontes):
        mm = json.loads((RAIZ / "results" / "ml" / f / "metricas.json").read_text())
        nomes = list(mm["modelos"])
        val = [mm["modelos"][n]["rmse_vetorial_ms"] for n in nomes]
        cores = [CINZA, "#B8BCC4"] + [AZUL if n == mm["modelo_escolhido_pela_cv"] else "#7C95BF" for n in nomes[2:]]
        ax.barh(range(len(nomes)), val, color=cores)
        for i, v in enumerate(val):
            ax.text(v + 0.03, i, br(round(v, 2)), va="center", fontsize=9)
        ax.set_yticks(range(len(nomes)), nomes)
        ax.invert_yaxis()
        ax.set_xlim(min(val) * 0.9, max(val) * 1.06)
        tit = "GFS 48 h (teste: 2026)" if f == "gfs" else "ERA5 (teste: 2025–2026)"
        ax.set_title(f"{tit}\n{mm['sondagens_teste']} sondagens de teste")
        ax.set_xlabel("RMSE vetorial do vento no teste (m/s)")
        ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "ml_modelos.png")
    plt.close(fig)


def fig_serie_qbo():
    p = RAIZ / "results" / "climatologia" / "serie_deriva_mensal.csv"
    s = pd.read_csv(p, parse_dates=["data"])
    fig, axs = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True)
    ax = axs[0]
    ax.plot(s["data"], s["dist_mediana_km"], color=AZUL, lw=1.2)
    ax.set_ylabel("distância mediana\nde pouso (km)")
    ax.set_title(f"Série temporal da deriva ({SITIO['curto']}, ERA5 12 UTC, Monte Carlo diário)")
    ax.grid(alpha=0.25)
    ax = axs[1]
    ax.bar(s["data"], s["anom_leste_km"], width=25, color=np.where(s["anom_leste_km"] > 0, VERMELHO, AZUL), alpha=0.8)
    ax.set_ylabel("anomalia da deriva\nleste–oeste (km)")
    ax2 = ax.twinx()
    ax2.plot(s["data"], s["qbo_u30"], color="k", lw=1.1)
    ax2.set_ylabel("QBO: vento em 30 hPa (m/s)")
    ax2.spines["right"].set_visible(True)
    j = sorted((RAIZ / "results" / "climatologia").glob(f"climatologia_{PADRAO}_*_*.json"))
    r = json.loads(j[-1].read_text()).get("correlacao_anomalia_leste_qbo30") if j else None
    ax.set_title(f"Anomalia (barras) × Oscilação Quase-Bienal (linha)   ·   correlação r = {br(r) if r is not None else '—'}")
    ax.grid(alpha=0.25)
    fig.savefig(FIG / "serie_qbo.png")
    plt.close(fig)


def fig_risco():
    j = json.loads((RAIZ / "results" / "risco" / "indicadores.json").read_text())
    pm = j["por_mes"]
    meses = sorted(pm, key=int)
    xx = np.arange(len(meses))
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(xx - 0.27, [pm[m]["p_area_habitada_pct"] for m in meses], 0.27, color=VERMELHO, label="área habitada (>100 hab/km²)")
    ax.bar(xx, [pm[m]["p_ate5km_aerodromo_pct"] for m in meses], 0.27, color=LARANJA, label="até 5 km de um aeródromo")
    ax.bar(xx + 0.27, [pm[m]["p_agua_pct"] for m in meses], 0.27, color=AZUL, label="água")
    ax.set_xticks(xx, [MESES[int(m) - 1] for m in meses])
    ax.set_ylabel("probabilidade de pouso (%)")
    ax2 = ax.twinx()
    ax2.plot(xx, [pm[m]["recuperacao_media"] for m in meses], "-o", color=VERDE, label="índice de recuperação")
    ax2.set_ylim(0, 1)
    ax2.set_ylabel("índice de recuperação (0–1)", color=VERDE)
    ax2.spines["right"].set_visible(True)
    rec = ", ".join(MESES[m - 1] for m in j.get("meses_recomendados", []))
    ax.set_title(f"Risco e recuperação por mês de lançamento ({SITIO['curto']})  ·  melhores meses: {rec}")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=8, loc="upper left", ncol=2)
    ax.grid(axis="y", alpha=0.25)
    fig.savefig(FIG / "risco_mensal.png")
    plt.close(fig)


def mapa_risco_h3():
    """Mapa web (folium) com os hexágonos H3: probabilidade de pouso, exposição, risco e recuperação."""
    import branca.colormap as cm
    import folium
    import geopandas as gpd

    g = gpd.read_parquet(RAIZ / "results" / "risco" / "risco_h3.parquet")
    g = g[g["p_ano"] > 0].copy()
    g["p_pct"] = g["p_ano"] * 100
    g["geometry"] = g.geometry.set_precision(1e-4)  # ~10 m: suficiente para hexágonos de ~2,6 km e deixa o HTML leve
    s = SITIO
    mp = folium.Map(location=[s["lat"], s["lon"]], zoom_start=8, tiles="OpenStreetMap",
                    control_scale=True)
    camadas = [("p_pct", "Probabilidade de pouso (% por hexágono, ano todo)", "YlGnBu", True),
               ("risco", "Índice de risco (pouso × exposição)", "YlOrRd", False),
               ("recuperacao", "Índice de recuperação (terreno aberto, plano, sem água)", "Greens", False)]
    for col, nome, paleta, mostrar in camadas:
        vmax = float(g[col].quantile(0.98)) or 1.0
        cmap = getattr(cm.linear, f"{paleta}_09").scale(0, vmax)
        cmap.caption = nome
        cols = list(dict.fromkeys(["h3", col, "p_pct", "populacao", "frac_urbano", "recuperacao", "geometry"]))
        gj = folium.GeoJson(
            g[cols].round(3).to_json(),
            name=nome, show=mostrar,
            style_function=lambda f, c=col, m=cmap, v=vmax: {"fillColor": m(min(f["properties"][c] or 0, v)), "color": None,
                                                              "weight": 0, "fillOpacity": 0.65},
            tooltip=folium.GeoJsonTooltip(fields=["h3", "p_pct", "populacao", "frac_urbano", "recuperacao"],
                                          aliases=["H3", "P(pouso) %", "habitantes", "fração urbana", "recuperação"]))
        gj.add_to(mp)
        if mostrar:
            cmap.add_to(mp)
    aer = pd.read_csv(RAIZ / "results" / "risco" / "aerodromos_area.csv")
    fa = folium.FeatureGroup(name="Aeródromos (OurAirports) — raio de 5 km", show=True)
    for _, a in aer.iterrows():
        folium.Circle([a["latitude_deg"], a["longitude_deg"]], radius=5000, color=VERMELHO, weight=1, fill=False,
                      tooltip=f"{a['ident']} — {a['name']}").add_to(fa)
    fa.add_to(mp)
    folium.Marker([s["lat"], s["lon"]], tooltip=f"Lançamento: {SITIO['nome']}", icon=folium.Icon(color="darkblue", icon="star")).add_to(mp)
    folium.LayerControl(collapsed=False).add_to(mp)
    SITE_MAPAS.mkdir(parents=True, exist_ok=True)
    mp.save(SITE_MAPAS / "mapa_risco_h3.html")


def mapa_brasil():
    """Mapa web da validação nacional: lançamento, último ponto observado e ponto simulado de cada voo."""
    import folium

    d = pd.read_csv(RAIZ / "results" / "validacao_brasil" / "validacao_voos.csv")
    tr = json.loads((RAIZ / "results" / "validacao_brasil" / "trilhas_simuladas.json").read_text())
    mp = folium.Map(location=[-15, -50], zoom_start=4, tiles="OpenStreetMap", control_scale=True)
    tel_dir = RAIZ / "data" / "processado" / "telemetria_voos_brasil"
    fo = folium.FeatureGroup(name="Trajetória observada (GNSS)", show=True)
    fs = folium.FeatureGroup(name="Trajetória simulada (GFS)", show=True)
    fp = folium.FeatureGroup(name="Pontos finais e erro", show=True)
    for _, r in d.iterrows():
        arq = tel_dir / f"{r['serial']}.parquet"
        if arq.exists():
            t = pd.read_parquet(arq, columns=["lat", "lon"]).iloc[::20]
            folium.PolyLine(t[["lat", "lon"]].values.tolist(), color=CINZA, weight=1.5, opacity=0.8).add_to(fo)
        if r["serial"] in tr:
            folium.PolyLine(tr[r["serial"]], color=LARANJA, weight=1.5, dash_array="4", opacity=0.9).add_to(fs)
        txt = f"{r['serial']} · {r['sitio']}<br>deriva {r['deriva_obs_km']:.0f} km · erro {r['erro_km']:.1f} km".replace(".", ",")
        folium.CircleMarker([r["obs_lat"], r["obs_lon"]], radius=4, color=AZUL, fill=True, popup=txt).add_to(fp)
        folium.CircleMarker([r["sim_lat"], r["sim_lon"]], radius=3, color=LARANJA, fill=True, popup=txt).add_to(fp)
    fo.add_to(mp)
    fs.add_to(mp)
    fp.add_to(mp)
    folium.LayerControl(collapsed=False).add_to(mp)
    SITE_MAPAS.mkdir(parents=True, exist_ok=True)
    mp.save(SITE_MAPAS / "mapa_brasil.html")


def br(x):
    """Número com vírgula decimal (padrão brasileiro)."""
    if isinstance(x, (int, np.integer)) or (isinstance(x, float) and float(x).is_integer() and abs(x) >= 10):
        return f"{round(x)}"
    return f"{x}".replace(".", ",")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        FIG.mkdir(parents=True, exist_ok=True)
        for nome in sys.argv[1:]:
            globals()[nome]()
    else:
        rodar()
