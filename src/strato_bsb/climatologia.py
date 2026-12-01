"""Climatologia mensal de pouso para lançamentos do Distrito Espacial (Monte Carlo com ERA5 diário, 12 UTC)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Geod

from .fisica import simular, vento_vel_dir
from .ventos import campo_era5, campo_era5_media_mensal, dias_era5

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results" / "climatologia"
GEOD = Geod(ellps="WGS84")

# Sítio e balão (hipóteses documentadas; ajustar com os dados reais do LASE/Distrito Espacial)
SITIOS = {
    "FCTE_Gama": {"lat": -15.989, "lon": -48.044, "h0": 1100.0, "nome": "UnB/FCTE Gama"},
}
BALAO = {"subida_media": 5.0, "subida_dp": 0.7, "estouro_medio": 28000.0, "estouro_dp": 2500.0,
         "w0_medio": 5.5, "w0_dp": 0.8, "ruido_vento_ms": 2.0, "h_solo": 1050.0}
SETORES = ["N", "NE", "L", "SE", "S", "SO", "O", "NO"]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _amostrar_params(n, rng):
    b = BALAO
    return (np.clip(rng.normal(b["subida_media"], b["subida_dp"], n), 2.5, 9),
            np.clip(rng.normal(b["estouro_medio"], b["estouro_dp"], n), 18000, 36000),
            np.clip(rng.normal(b["w0_medio"], b["w0_dp"], n), 3, 9))


def _stats(lat0, lon0, lats, lons):
    az, _, d = GEOD.inv(np.full(lats.shape, lon0), np.full(lats.shape, lat0), lons, lats)
    d = d / 1000
    az = az % 360
    setor = ((az + 22.5) // 45).astype(int) % 8
    ve = d * np.sin(np.radians(az))
    vn = d * np.cos(np.radians(az))
    cx, cy = ve.mean(), vn.mean()
    r_disp = np.hypot(ve - cx, vn - cy)
    return {
        "n": len(d),
        "distancia_mediana_km": round(float(np.median(d)), 1),
        "distancia_p90_km": round(float(np.percentile(d, 90)), 1),
        "pct_ate_30km": round(float((d <= 30).mean() * 100), 1),
        "pct_ate_60km": round(float((d <= 60).mean() * 100), 1),
        "direcao_media_graus": round(float(np.degrees(np.arctan2(cx, cy)) % 360), 0),
        "deslocamento_medio_km": round(float(np.hypot(cx, cy)), 1),
        "raio_dispersao_r90_km": round(float(np.percentile(r_disp, 90)), 1),
        "prob_setor_pct": {s: round(float((setor == i).mean() * 100), 1) for i, s in enumerate(SETORES)},
    }


def rodar(ano: int = 2025, n_por_dia: int = 40, sitio: str = "FCTE_Gama", semente: int = 42):
    RES.mkdir(parents=True, exist_ok=True)
    s = SITIOS[sitio]
    rng = np.random.default_rng(semente)
    pousos = []
    for dia in dias_era5(ano):
        campo = campo_era5(dia)
        sub, est, w0 = _amostrar_params(n_por_dia, rng)
        r = simular(campo, np.full(n_por_dia, s["lat"]), s["lon"], s["h0"], sub, est, w0,
                    h_solo=BALAO["h_solo"], ruido_vento=BALAO["ruido_vento_ms"], rng=rng)
        pousos.append(pd.DataFrame({"data": str(dia), "mes": dia.month, "lat": r["lat"], "lon": r["lon"],
                                    "duracao_min": r["duracao_s"] / 60}))
    df = pd.concat(pousos, ignore_index=True)
    df.to_parquet(RES / f"pousos_{sitio}_{ano}.parquet")
    # mesma simulação com o vento MÉDIO MENSAL (comparação pedida pelo professor)
    estat, estat_m = {}, {}
    for mes in range(1, 13):
        m = df[df["mes"] == mes]
        if m.empty:
            continue
        estat[MESES[mes - 1]] = _stats(s["lat"], s["lon"], m["lat"].to_numpy(), m["lon"].to_numpy())
        cm = campo_era5_media_mensal(ano, mes)
        n = len(m)
        sub, est, w0 = _amostrar_params(n, rng)
        rm = simular(cm, np.full(n, s["lat"]), s["lon"], s["h0"], sub, est, w0,
                     h_solo=BALAO["h_solo"], ruido_vento=BALAO["ruido_vento_ms"], rng=rng)
        estat_m[MESES[mes - 1]] = _stats(s["lat"], s["lon"], rm["lat"], rm["lon"])
        pd.DataFrame({"mes": mes, "lat": rm["lat"], "lon": rm["lon"]}).to_parquet(RES / f"pousos_media_mensal_{mes:02d}.parquet")
    saida = {"sitio": s, "balao": BALAO, "ano_era5": ano, "simulacoes_por_dia": n_por_dia,
             "vento_diario": estat, "vento_medio_mensal": estat_m}
    (RES / f"climatologia_{sitio}_{ano}.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False))
    return df, saida


def perfil_vento_mensal(ano: int = 2025, lat: float = -15.989, lon: float = -48.044):
    """Vento médio (u, v) por mês e altitude no sítio, para a figura mês × altitude."""
    linhas = []
    for dia in dias_era5(ano):
        c = campo_era5(dia)
        for k, z in enumerate(c.z):
            u, v = c.amostrar(np.array([lat]), np.array([lon]), np.array([z]))
            linhas.append({"mes": dia.month, "alt_km": z / 1000, "u": float(u[0]), "v": float(v[0])})
    df = pd.DataFrame(linhas)
    g = df.groupby(["mes", "alt_km"])[["u", "v"]].mean().reset_index()
    g["vel"], g["dir"] = vento_vel_dir(g["u"], g["v"])
    RES.mkdir(parents=True, exist_ok=True)
    g.to_csv(RES / "perfil_vento_mensal.csv", index=False)
    return g


if __name__ == "__main__":
    _, s = rodar()
    for mes, e in s["vento_diario"].items():
        em = s["vento_medio_mensal"][mes]
        print(mes, e["distancia_mediana_km"], e["direcao_media_graus"], "R90 diario", e["raio_dispersao_r90_km"], "R90 mensal", em["raio_dispersao_r90_km"])
    perfil_vento_mensal()
