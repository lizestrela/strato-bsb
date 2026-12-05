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
    # Instituto de Física, campus Darcy Ribeiro (Asa Norte) — local de lançamento do Distrito Espacial.
    # h0 = altitude do terreno no Copernicus DEM GLO-30.
    "UnB_Darcy": {"lat": -15.7638, "lon": -47.8695, "h0": 1030.0, "nome": "UnB — campus Darcy Ribeiro",
                  "curto": "UnB Darcy Ribeiro"},
    "FCTE_Gama": {"lat": -15.989, "lon": -48.044, "h0": 1100.0, "nome": "UnB/FCTE Gama", "curto": "FCTE Gama"},
}
SITIO_PADRAO = "UnB_Darcy"
BALAO = {"subida_media": 5.0, "subida_dp": 0.7, "estouro_medio": 28000.0, "estouro_dp": 2500.0,
         "w0_medio": 5.5, "w0_dp": 0.8, "ruido_vento_ms": 1.0, "h_solo": 1050.0}
# ruido_vento_ms = 1,0 m/s: valor que calibra as regiões de 50%/90% com vento de ANÁLISE (validação nacional, 105 voos).
# Na previsão o ruído cresce com a antecedência (validacao.antecedencia): ver previsao.RUIDO_POR_ANTECEDENCIA.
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


def rodar(ano: int = 2025, n_por_dia: int = 40, sitio: str = SITIO_PADRAO, semente: int = 42, dt: float = 20.0):
    RES.mkdir(parents=True, exist_ok=True)
    s = SITIOS[sitio]
    rng = np.random.default_rng(semente)
    pousos = []
    for dia in dias_era5(ano):
        campo = campo_era5(dia)
        sub, est, w0 = _amostrar_params(n_por_dia, rng)
        r = simular(campo, np.full(n_por_dia, s["lat"]), s["lon"], s["h0"], sub, est, w0,
                    h_solo=BALAO["h_solo"], ruido_vento=BALAO["ruido_vento_ms"], rng=rng, dt=dt)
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
                     h_solo=BALAO["h_solo"], ruido_vento=BALAO["ruido_vento_ms"], rng=rng, dt=dt)
        estat_m[MESES[mes - 1]] = _stats(s["lat"], s["lon"], rm["lat"], rm["lon"])
        pd.DataFrame({"mes": mes, "lat": rm["lat"], "lon": rm["lon"]}).to_parquet(RES / f"pousos_media_mensal_{mes:02d}.parquet")
    saida = {"sitio": s, "balao": BALAO, "ano_era5": ano, "simulacoes_por_dia": n_por_dia,
             "vento_diario": estat, "vento_medio_mensal": estat_m}
    (RES / f"climatologia_{sitio}_{ano}.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False))
    return df, saida


def rodar_multianual(anos=range(2015, 2026), n_por_dia: int = 20, sitio: str = SITIO_PADRAO, semente: int = 7,
                     cada_n_dias: int = 2, dt: float = 20.0):
    """Climatologia de vários anos (ERA5 12 UTC): estatística mensal robusta + série temporal da deriva.

    Usa um dia a cada `cada_n_dias` e passo de integração `dt` = 20 s para caber em CI/notebook de 2 núcleos
    (o teste de convergência mostra diferença de metros entre 10 e 20 s; dias vizinhos são muito correlacionados).
    """
    RES.mkdir(parents=True, exist_ok=True)
    s = SITIOS[sitio]
    rng = np.random.default_rng(semente)
    pousos = []
    for ano in anos:
        for dia in dias_era5(ano)[::cada_n_dias]:
            campo = campo_era5(dia)
            sub, est, w0 = _amostrar_params(n_por_dia, rng)
            r = simular(campo, np.full(n_por_dia, s["lat"]), s["lon"], s["h0"], sub, est, w0,
                        h_solo=BALAO["h_solo"], ruido_vento=BALAO["ruido_vento_ms"], rng=rng, dt=dt)
            pousos.append(pd.DataFrame({"data": str(dia), "ano": dia.year, "mes": dia.month,
                                        "lat": r["lat"].astype("float32"), "lon": r["lon"].astype("float32")}))
        print("climatologia", ano, flush=True)
    df = pd.concat(pousos, ignore_index=True)
    a0, a1 = min(anos), max(anos)
    df.to_parquet(RES / f"pousos_{sitio}_{a0}_{a1}.parquet")
    estat = {MESES[m - 1]: _stats(s["lat"], s["lon"], g["lat"].to_numpy(), g["lon"].to_numpy()) for m, g in df.groupby("mes")}
    # série temporal: deriva média de cada mês de cada ano (vetor leste/norte em km)
    az, _, d = GEOD.inv(np.full(len(df), s["lon"]), np.full(len(df), s["lat"]), df["lon"].to_numpy(), df["lat"].to_numpy())
    df["leste_km"] = d / 1000 * np.sin(np.radians(az))
    df["norte_km"] = d / 1000 * np.cos(np.radians(az))
    df["dist_km"] = d / 1000
    serie = df.groupby(["ano", "mes"]).agg(leste_km=("leste_km", "mean"), norte_km=("norte_km", "mean"),
                                           dist_mediana_km=("dist_km", "median")).reset_index()
    serie["data"] = pd.to_datetime({"year": serie["ano"], "month": serie["mes"], "day": 15})
    clim = serie.groupby("mes")[["leste_km", "norte_km", "dist_mediana_km"]].transform("mean")
    serie["anom_leste_km"] = serie["leste_km"] - clim["leste_km"]
    serie["anom_norte_km"] = serie["norte_km"] - clim["norte_km"]
    qbo = indice_qbo()
    serie = serie.merge(qbo, on=["ano", "mes"], how="left")
    serie.to_csv(RES / "serie_deriva_mensal.csv", index=False)
    ok = serie["qbo_u30"].notna()
    corr = float(np.corrcoef(serie.loc[ok, "anom_leste_km"], serie.loc[ok, "qbo_u30"])[0, 1]) if ok.sum() > 10 else None
    variab = serie.groupby("mes")["dist_mediana_km"].agg(["min", "max", "std"]).round(1)
    saida = {"sitio": s, "balao": BALAO, "anos": [int(a0), int(a1)], "dias": int(df["data"].nunique()),
             "simulacoes_por_dia": n_por_dia, "um_dia_a_cada": cada_n_dias, "passo_s": dt, "n_pousos": len(df), "vento_diario": estat,
             "variabilidade_interanual_dist_mediana_km": {MESES[m - 1]: variab.loc[m].to_dict() for m in variab.index},
             "correlacao_anomalia_leste_qbo30": round(corr, 2) if corr is not None else None}
    (RES / f"climatologia_{sitio}_{a0}_{a1}.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False))
    return df, saida


def indice_qbo() -> pd.DataFrame:
    """Índice QBO (vento zonal médio equatorial em 30 hPa, NOAA CPC) — explica parte da variação entre anos."""
    arq = RAIZ / "data" / "qbo_u30.index"
    if not arq.exists():
        from .dados import _get

        arq.write_bytes(_get("https://www.cpc.ncep.noaa.gov/data/indices/qbo.u30.index").content)
    linhas = arq.read_text().splitlines()
    i0 = next(i for i, ln in enumerate(linhas) if ln.startswith("YEAR")) + 1
    regs = []
    for ln in linhas[i0:]:
        if not ln[:4].strip().isdigit():
            break
        ano = int(ln[:4])
        for m in range(12):
            v = float(ln[4 + 7 * m: 11 + 7 * m])
            if v > -999:
                regs.append((ano, m + 1, v))
    return pd.DataFrame(regs, columns=["ano", "mes", "qbo_u30"])


def perfil_vento_mensal(ano: int | list = 2025, lat: float = SITIOS[SITIO_PADRAO]["lat"], lon: float = SITIOS[SITIO_PADRAO]["lon"]):
    """Vento médio (u, v) por mês e altitude no sítio, para a figura mês × altitude."""
    linhas = []
    anos = [ano] if isinstance(ano, int) else list(ano)
    for dia in [d for a in anos for d in dias_era5(a)]:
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
    import sys

    if "multianual" in sys.argv:
        _, s = rodar_multianual()
        print(json.dumps({k: s[k] for k in ("anos", "dias", "n_pousos", "correlacao_anomalia_leste_qbo30")}))
        perfil_vento_mensal(list(range(2015, 2026)))
        raise SystemExit
    _, s = rodar()
    for mes, e in s["vento_diario"].items():
        em = s["vento_medio_mensal"][mes]
        print(mes, e["distancia_mediana_km"], e["direcao_media_graus"], "R90 diario", e["raio_dispersao_r90_km"], "R90 mensal", em["raio_dispersao_r90_km"])
