"""Validação (hindcast): simula cada voo real com o vento da análise GFS e compara o pouso previsto com o observado."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Geod

from .fisica import isa_altitude, simular
from .ventos import campo_era5_media_mensal, campo_gfs, ciclo_mais_proximo

RAIZ = Path(__file__).resolve().parents[2]
GEOD = Geod(ellps="WGS84")
RES = RAIZ / "results" / "validacao"


def _erro_km(lat_p, lon_p, lat_o, lon_o):
    _, _, d = GEOD.inv(lon_p, lat_p, lon_o, lat_o)
    return d / 1000


def rodar() -> pd.DataFrame:
    RES.mkdir(parents=True, exist_ok=True)
    voos = pd.read_parquet(RAIZ / "data" / "processado" / "voos.parquet")
    voos = voos[voos["pouso_confiavel"]].reset_index(drop=True)
    linhas, trilhas = [], {}
    for _, v in voos.iterrows():
        t0 = v["lancamento_utc"].to_pydatetime()
        ciclo = ciclo_mais_proximo(t0)
        try:
            campo = campo_gfs(ciclo)
        except FileNotFoundError:
            continue
        args = {"lat0": v["lat0"], "lon0": v["lon0"], "h0": v["h0"], "subida": v["taxa_subida"],
                    "estouro": v["estouro_m"], "w0": v["w0"], "h_solo": v["h_solo"]}
        r = simular(campo, guardar_trilha=True, **args)
        r50 = simular(campo.truncado(isa_altitude(50.0)), **args)
        linha = {
            "serial": v["serial"], "lancamento_utc": t0.isoformat(), "ciclo_gfs": ciclo.isoformat(),
            "deriva_obs_km": v["deriva_km"],
            "pouso_obs_lat": v["pouso_lat"], "pouso_obs_lon": v["pouso_lon"],
            "pouso_sim_lat": float(r["lat"][0]), "pouso_sim_lon": float(r["lon"][0]),
            "erro_gfs_km": float(_erro_km(r["lat"][0], r["lon"][0], v["pouso_lat"], v["pouso_lon"])),
            "erro_gfs_ate50hpa_km": float(_erro_km(r50["lat"][0], r50["lon"][0], v["pouso_lat"], v["pouso_lon"])),
            "duracao_sim_min": float(r["duracao_s"][0] / 60), "duracao_obs_min": v["duracao_min"],
        }
        # vento climatológico: média mensal ERA5 (mesmo mês, ano anterior) no lugar do vento do dia
        try:
            cm = campo_era5_media_mensal(t0.year - 1, t0.month)
            rm = simular(cm, **args)
            linha["erro_media_mensal_km"] = float(_erro_km(rm["lat"][0], rm["lon"][0], v["pouso_lat"], v["pouso_lon"]))
        except (FileNotFoundError, ValueError):
            linha["erro_media_mensal_km"] = np.nan
        linhas.append(linha)
        tr = r["trilha"][0]
        trilhas[v["serial"]] = tr[:: 6, :2].round(5).tolist()
    df = pd.DataFrame(linhas)
    # baseline de persistência: pouso = lançamento + deslocamento médio dos OUTROS voos
    dlat = voos.set_index("serial")["pouso_lat"] - voos.set_index("serial")["lat0"]
    dlon = voos.set_index("serial")["pouso_lon"] - voos.set_index("serial")["lon0"]
    v0 = voos.set_index("serial")
    erros_p = []
    for s in df["serial"]:
        outros = [x for x in df["serial"] if x != s]
        plat = v0.loc[s, "lat0"] + dlat[outros].mean()
        plon = v0.loc[s, "lon0"] + dlon[outros].mean()
        erros_p.append(float(_erro_km(plat, plon, v0.loc[s, "pouso_lat"], v0.loc[s, "pouso_lon"])))
    df["erro_persistencia_km"] = erros_p
    df.to_csv(RES / "validacao_voos.csv", index=False)
    (RES / "trilhas_simuladas.json").write_text(json.dumps(trilhas))

    def resumo(col):
        x = df[col].dropna()
        return {"n": len(x), "media_km": round(float(x.mean()), 2), "mediana_km": round(float(x.median()), 2),
                "p90_km": round(float(np.percentile(x, 90)), 2), "max_km": round(float(x.max()), 2)}

    met = {
        "voos_validados": len(df),
        "periodo": [df["lancamento_utc"].min(), df["lancamento_utc"].max()],
        "deriva_observada_mediana_km": round(float(df["deriva_obs_km"].median()), 2),
        "simulador_gfs": resumo("erro_gfs_km"),
        "simulador_gfs_vento_ate_50hPa": resumo("erro_gfs_ate50hpa_km"),
        "vento_medio_mensal_era5": resumo("erro_media_mensal_km"),
        "persistencia_deriva_media": resumo("erro_persistencia_km"),
        "erro_relativo_mediano": round(float((df["erro_gfs_km"] / df["deriva_obs_km"]).median()), 3),
    }
    (RES / "metricas.json").write_text(json.dumps(met, indent=2, ensure_ascii=False))
    return df, met




# ----------------------------------------------------------------------------- erro × antecedência da previsão
LEADS = [0, 24, 48, 72, 96, 120]
SIGMAS_LEAD = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0]


def antecedencia(n_mc: int = 200) -> dict:
    """Simula cada voo de Brasília com o vento PREVISTO 1 a 5 dias antes (GFS f024–f120) e mede o erro de pouso.

    É o cenário real de uso: a equipe decide o lançamento dias antes, com previsão, não com análise.
    Para cada antecedência também mede qual ruído de vento deixa as regiões de 50/90% calibradas.
    """
    import datetime as dt

    from scipy.stats import chi2

    voos = pd.read_parquet(RAIZ / "data" / "processado" / "voos.parquet")
    voos = voos[voos["pouso_confiavel"]].reset_index(drop=True)
    rng = np.random.default_rng(1)
    linhas = []
    for _, v in voos.iterrows():
        t0 = v["lancamento_utc"].to_pydatetime()
        valido = ciclo_mais_proximo(t0)
        args = {"lat0": v["lat0"], "lon0": v["lon0"], "h0": v["h0"], "subida": v["taxa_subida"],
                "estouro": v["estouro_m"], "w0": v["w0"], "h_solo": v["h_solo"]}
        for lead in LEADS:
            ciclo = valido - dt.timedelta(hours=lead)
            try:
                campo = campo_gfs(ciclo) if lead == 0 else campo_gfs(ciclo, "gfs_antecedencia", lead)
            except FileNotFoundError:
                continue
            r = simular(campo, **args)
            linha = {"serial": v["serial"], "lead_h": lead,
                     "erro_km": float(_erro_km(r["lat"][0], r["lon"][0], v["pouso_lat"], v["pouso_lon"]))}
            kx = 111.32 * np.cos(np.radians(v["lat0"]))
            for s in SIGMAS_LEAD:
                rm = simular(campo, np.full(n_mc, v["lat0"]), v["lon0"], v["h0"], v["taxa_subida"], v["estouro_m"], v["w0"],
                             h_solo=v["h_solo"], ruido_vento=s, rng=rng)
                x, y = rm["lon"] * kx, rm["lat"] * 110.57
                c = np.cov(x, y) + np.eye(2) * 1e-6
                d = np.array([v["pouso_lon"] * kx - x.mean(), v["pouso_lat"] * 110.57 - y.mean()])
                linha[f"conf_s{s:g}"] = float(chi2.cdf(d @ np.linalg.solve(c, d), 2))
            linhas.append(linha)
    df = pd.DataFrame(linhas)
    df.to_csv(RES / "erro_antecedencia.csv", index=False)
    out = {}
    for lead, g in df.groupby("lead_h"):
        cal = {f"{s:g}": {"c50": round(float((g[f"conf_s{s:g}"] <= 0.5).mean()), 2),
                          "c90": round(float((g[f"conf_s{s:g}"] <= 0.9).mean()), 2)} for s in SIGMAS_LEAD}
        melhor = min(cal, key=lambda k: abs(cal[k]["c50"] - 0.5) + abs(cal[k]["c90"] - 0.9))
        out[int(lead)] = {"n": len(g), "mediana_km": round(float(g["erro_km"].median()), 1),
                          "media_km": round(float(g["erro_km"].mean()), 1),
                          "p90_km": round(float(np.percentile(g["erro_km"], 90)), 1),
                          "ruido_calibrado_ms": float(melhor), "cobertura": cal[melhor]}
    (RES / "antecedencia.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    return out


if __name__ == "__main__":
    import sys

    if "antecedencia" in sys.argv:
        print(json.dumps(antecedencia(), indent=2, ensure_ascii=False))
    else:
        df, met = rodar()
        print(df.round(2).to_string())
        print(json.dumps(met, indent=2, ensure_ascii=False))
