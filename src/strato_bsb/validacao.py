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


if __name__ == "__main__":
    df, met = rodar()
    print(df.round(2).to_string())
    print(json.dumps(met, indent=2, ensure_ascii=False))
