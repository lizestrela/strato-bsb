"""Figuras do projeto (PNG em results/figuras) e mapa interativo (site/mapa.html)."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
FIG = RAIZ / "results" / "figuras"
AZUL, LARANJA, CINZA, VERDE, VERMELHO = "#1B3A6B", "#E07A1F", "#8A8F98", "#2E7D5B", "#B23A3A"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "figure.dpi": 130, "savefig.bbox": "tight"})


def _km(lat, lon, lat0, lon0):
    return (np.asarray(lon) - lon0) * 111.32 * np.cos(np.radians(lat0)), (np.asarray(lat) - lat0) * 110.57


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
        ax.text(i + 0.31, d.median(), f"{d.median():.1f} km", va="center", ha="left", fontsize=10, fontweight="bold")
    ax.set_xticks(range(1, 5), nomes)
    ax.set_ylabel("erro no ponto de pouso (km)")
    ax.set_title(f"Erro de pouso: deriva observada mediana = {m['deriva_observada_mediana_km']:.0f} km")
    ax.grid(axis="y", alpha=0.25)
    fig.savefig(FIG / "validacao_erros.png")
    plt.close(fig)


def fig_climatologia():
    j = json.loads((RAIZ / "results" / "climatologia" / "climatologia_FCTE_Gama_2025.json").read_text())
    s = j["sitio"]
    df = pd.read_parquet(RAIZ / "results" / "climatologia" / "pousos_FCTE_Gama_2025.parquet")
    fig, axs = plt.subplots(3, 4, figsize=(12, 9.4), sharex=True, sharey=True)
    lim = 90
    for mes, ax in zip(range(1, 13), axs.flat):
        m = df[df["mes"] == mes]
        x, y = _km(m["lat"], m["lon"], s["lat"], s["lon"])
        ax.hexbin(x, y, gridsize=28, extent=(-lim, lim, -lim, lim), cmap="Blues", mincnt=1, bins="log")
        mm = pd.read_parquet(RAIZ / "results" / "climatologia" / f"pousos_media_mensal_{mes:02d}.parquet")
        xm, ym = _km(mm["lat"], mm["lon"], s["lat"], s["lon"])
        ax.scatter(xm[::6], ym[::6], s=2, color=LARANJA, alpha=0.5)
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
    fig.suptitle("Onde cai um balão lançado da UnB/FCTE Gama às 9h — ERA5 2025, 40 simulações por dia\n"
                 "azul: vento diário (densidade de pousos)   ·   laranja: vento médio do mês   ·   círculos: 30 e 60 km",
                 fontsize=12, fontweight="bold")
    fig.savefig(FIG / "climatologia_mensal.png")
    plt.close(fig)

    meses = [m for m in MESES if m in j["vento_diario"]]
    r_d = [j["vento_diario"][m]["raio_dispersao_r90_km"] for m in meses]
    r_m = [j["vento_medio_mensal"][m]["raio_dispersao_r90_km"] for m in meses]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    xx = np.arange(len(meses))
    ax.bar(xx - 0.2, r_d, 0.4, color=AZUL, label="vento diário (12 UTC)")
    ax.bar(xx + 0.2, r_m, 0.4, color=LARANJA, label="vento médio mensal")
    ax.set_xticks(xx, meses)
    ax.set_ylabel("raio que contém 90% dos pousos (km)")
    ax.set_title("O vento médio mensal esconde a dispersão real dos pousos")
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
    ax.set_title("Vento médio sobre a FCTE (ERA5 2025, 12 UTC)\ncor = componente leste-oeste u (m/s); setas = direção para onde sopra")
    fig.colorbar(im, ax=ax, label="u (m/s)  ·  vermelho: de oeste  ·  azul: de leste")
    fig.savefig(FIG / "perfil_vento.png")
    plt.close(fig)


def mapa_interativo():
    import folium
    from folium.plugins import HeatMap

    j = json.loads((RAIZ / "results" / "climatologia" / "climatologia_FCTE_Gama_2025.json").read_text())
    s = j["sitio"]
    df = pd.read_parquet(RAIZ / "results" / "climatologia" / "pousos_FCTE_Gama_2025.parquet")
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
    folium.Marker([s["lat"], s["lon"]], tooltip="Lançamento: UnB/FCTE Gama",
                  icon=folium.Icon(color="darkblue", icon="star")).add_to(mp)
    for r in (30, 60):
        folium.Circle([s["lat"], s["lon"]], radius=r * 1000, color=CINZA, weight=1, fill=False,
                      tooltip=f"{r} km da FCTE").add_to(mp)
    folium.LayerControl(collapsed=False).add_to(mp)
    (RAIZ / "site").mkdir(exist_ok=True)
    mp.save(RAIZ / "site" / "mapa.html")


def rodar():
    FIG.mkdir(parents=True, exist_ok=True)
    fig_validacao()
    fig_climatologia()
    fig_previsao()
    mapa_interativo()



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
    ax.scatter([0], [0], marker="*", s=160, color="k", zorder=5, label="UnB/FCTE Gama")
    ax.set_aspect("equal")
    ax.grid(alpha=0.25)
    ax.set_xlabel("leste (km)")
    ax.set_ylabel("norte (km)")
    ger = _dt.datetime.fromisoformat(j["gerado_em_utc"]).strftime("%d/%m/%Y")
    ax.set_title(f"Previsão para os próximos lançamentos (GFS de {ger})\nlinha cheia: 50% dos pousos · tracejada: 90%")
    ax.legend(frameon=False, fontsize=9, loc="best")
    fig.savefig(FIG / "previsao.png")
    plt.close(fig)


if __name__ == "__main__":
    rodar()
