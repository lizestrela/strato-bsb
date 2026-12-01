"""Validação em escala nacional (América do Sul) com todos os voos recebidos pelo SondeHub.

Para cada voo com recepção desde o lançamento e descida registrada:
  1. hindcast com o vento da análise GFS (0,25°, grade 8°N–38°S, 78°W–32°W) e solo pela orografia do GFS;
  2. compara o ponto simulado com o ÚLTIMO ponto observado na descida (ou o pouso, se detectado):
     a simulação é interrompida na mesma altitude do último quadro recebido, então nenhuma extrapolação entra no erro;
  3. extrai o vento medido pela própria sonda na subida (derivada da posição GNSS) e compara com o GFS por camada;
  4. mede a cobertura das regiões de 50% e 90% do Monte Carlo para vários níveis de ruído de vento,
     escolhendo o ruído que deixa o modelo calibrado (cobertura observada ≈ nominal).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Geod
from scipy.stats import chi2

from .fisica import simular
from .ventos import campo_gfs, ciclo_mais_proximo, orografia

RAIZ = Path(__file__).resolve().parents[2]
GEOD = Geod(ellps="WGS84")
RES = RAIZ / "results" / "validacao_brasil"
TEL = RAIZ / "data" / "processado" / "telemetria_voos_brasil"
SIGMAS = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
N_MC = 200


def _sitios() -> pd.DataFrame:
    d = json.loads((RAIZ / "data" / "sondehub_sites.json").read_text())
    linhas = []
    for k, v in d.items():
        pos = v.get("position")
        if pos:
            linhas.append({"wmo": k, "nome": v.get("station_name", k), "lon": pos[0], "lat": pos[1]})
    return pd.DataFrame(linhas)


def _nomear(lat, lon, sitios: pd.DataFrame) -> tuple[str, str]:
    _, _, d = GEOD.inv(np.full(len(sitios), lon), np.full(len(sitios), lat), sitios["lon"].to_numpy(), sitios["lat"].to_numpy())
    i = int(np.argmin(d))
    if d[i] < 40_000:
        return sitios["wmo"].iloc[i], sitios["nome"].iloc[i].replace(" (Brazil)", "").replace(" (Argentina)", "")
    return f"{lat:.1f},{lon:.1f}", f"{lat:.1f}, {lon:.1f}"


# Macrorregião (IBGE) dos sítios de radiossondagem conhecidos (código WMO/SondeHub → região)
REGIAO_WMO = {"83378": "Centro-Oeste", "83362": "Centro-Oeste", "83612": "Centro-Oeste", "83554": "Centro-Oeste",
              "83746": "Sudeste", "83779": "Sudeste", "83566": "Sudeste", "83525": "Sudeste", "83649": "Sudeste",
              "83899": "Sul", "83840": "Sul", "83768": "Sul", "83937": "Sul", "83827": "Sul", "83971": "Sul",
              "83952": "Sul", "83928": "Sul",
              "82599": "Nordeste", "-66": "Nordeste", "-9": "Nordeste", "82281": "Nordeste", "82983": "Nordeste",
              "82022": "Norte", "82332": "Norte", "82193": "Norte", "82824": "Norte", "83208": "Norte", "82705": "Norte"}


def _regiao(lat: float, lon: float, wmo: str | None = None) -> str:
    """Macrorregião (IBGE) do sítio de lançamento; fora do Brasil = 'Exterior'."""
    if wmo is not None and str(wmo) in REGIAO_WMO:
        return REGIAO_WMO[str(wmo)]
    if lon < -57.6 and lat < -21.5 or lat < -33.8 or lon < -73.9:
        return "Exterior"
    if lat > -1.0 and lon < -49:
        return "Norte"
    if lat < -24.0 or (lat < -22.5 and lon < -48.0):
        return "Sul"
    if lon > -41.5 and lat > -18.0:
        return "Nordeste"
    if lat < -14.0 and lon > -51.0:
        return "Sudeste" if lon > -48.0 or lat < -20.0 else "Centro-Oeste"
    if lon < -50.0:
        return "Centro-Oeste" if lat < -7.5 else "Norte"
    return "Nordeste"


def selecionar(voos: pd.DataFrame, h_terreno) -> pd.DataFrame:
    terreno0 = np.array([h_terreno(a, b) for a, b in zip(voos["lat0"], voos["lon0"])])
    v = voos.assign(terreno0=terreno0)
    ok = (
        (v["h0"] - v["terreno0"] < 600)           # recepção desde o lançamento
        & (v["estouro_m"] > 15000)
        & v["tem_descida"]
        & ((v["ultimo_alt_m"] < 8000) | v["pouso_detectado"])  # descida acompanhada até baixa altitude
        & (v["taxa_subida"].between(2.5, 10))
    )
    return v[ok].reset_index(drop=True)


def _vento_da_sonda(tel: pd.DataFrame, janela_s: float = 60.0) -> pd.DataFrame:
    """Vento horizontal na subida pela derivada da posição GNSS (média móvel de ~60 s)."""
    alt = tel["alt"].to_numpy()
    ib = int(np.argmax(alt))
    s = tel.iloc[: ib + 1]
    t = (s["datetime"] - s["datetime"].iloc[0]).dt.total_seconds().to_numpy()
    lat, lon, h = s["lat"].to_numpy(), s["lon"].to_numpy(), s["alt"].to_numpy()
    out = []
    j = 0
    for i in range(len(s)):
        while j < len(s) and t[j] - t[i] < janela_s:
            j += 1
        if j >= len(s):
            break
        dtt = t[j] - t[i]
        if dtt <= 0:
            continue
        az, _, d = GEOD.inv(lon[i], lat[i], lon[j], lat[j])
        vel = d / dtt
        out.append(((lat[i] + lat[j]) / 2, (lon[i] + lon[j]) / 2, (h[i] + h[j]) / 2,
                    vel * np.sin(np.radians(az)), vel * np.cos(np.radians(az))))
    df = pd.DataFrame(out, columns=["lat", "lon", "alt", "u_obs", "v_obs"])
    # uma amostra a cada ~250 m de altitude (evita autocorrelação de amostras vizinhas)
    df["camada"] = (df["alt"] // 250).astype(int)
    return df.groupby("camada").first().reset_index(drop=True)


def _cobertura(lats, lons, lat_o, lon_o, lat0):
    """Distância de Mahalanobis² do ponto observado à nuvem Monte Carlo (em km) → nível de confiança."""
    kx = 111.32 * np.cos(np.radians(lat0))
    x, y = lons * kx, lats * 110.57
    c = np.cov(x, y) + np.eye(2) * 1e-6
    d = np.array([lon_o * kx - x.mean(), lat_o * 110.57 - y.mean()])
    m2 = float(d @ np.linalg.solve(c, d))
    return float(chi2.cdf(m2, 2))


def rodar(limite: int | None = None):
    RES.mkdir(parents=True, exist_ok=True)
    h_terreno = orografia("gfs_brasil")
    voos = pd.read_parquet(RAIZ / "data" / "processado" / "voos_brasil.parquet")
    sel = selecionar(voos, h_terreno)
    if limite:
        sel = sel.head(limite)
    sitios = _sitios()
    w0_padrao = float(sel["w0"].median())
    linhas, ventos, trilhas = [], [], {}
    rng = np.random.default_rng(42)
    for _, v in sel.iterrows():
        t0 = v["lancamento_utc"].to_pydatetime()
        ciclo = ciclo_mais_proximo(t0)
        try:
            campo = campo_gfs(ciclo, "gfs_brasil")
        except FileNotFoundError:
            continue
        tel = pd.read_parquet(TEL / f"{v['serial']}.parquet")
        ult = tel.iloc[-1]
        alvo_h = float(v["h_solo"]) if v["pouso_detectado"] else float(ult["alt"])
        alvo_lat, alvo_lon = float(ult["lat"]), float(ult["lon"])
        w0 = v["w0"] if np.isfinite(v["w0"]) else w0_padrao
        args = {"lat0": v["lat0"], "lon0": v["lon0"], "h0": v["h0"], "subida": v["taxa_subida"],
                "estouro": v["estouro_m"], "w0": w0, "h_solo": alvo_h}
        r = simular(campo, guardar_trilha=True, **args)
        _, _, erro = GEOD.inv(r["lon"][0], r["lat"][0], alvo_lon, alvo_lat)
        _, _, deriva = GEOD.inv(v["lon0"], v["lat0"], alvo_lon, alvo_lat)
        wmo, nome = _nomear(v["lat0"], v["lon0"], sitios)
        linha = {
            "serial": v["serial"], "lancamento_utc": t0.isoformat(), "ciclo_gfs": ciclo.isoformat(),
            "wmo": wmo, "sitio": nome, "regiao": _regiao(v["lat0"], v["lon0"], wmo),
            "lat0": v["lat0"], "lon0": v["lon0"], "h0": v["h0"],
            "taxa_subida": v["taxa_subida"], "estouro_m": v["estouro_m"], "w0": w0,
            "alvo_alt_m": alvo_h, "pouso_detectado": bool(v["pouso_detectado"]),
            "obs_lat": alvo_lat, "obs_lon": alvo_lon, "sim_lat": float(r["lat"][0]), "sim_lon": float(r["lon"][0]),
            "deriva_obs_km": deriva / 1000, "erro_km": erro / 1000,
            "duracao_obs_min": float((ult["datetime"] - tel["datetime"].iloc[0]).total_seconds() / 60),
            "duracao_sim_min": float(r["duracao_s"][0] / 60),
        }
        # Monte Carlo: ruído de vento constante por trajetória, parâmetros do balão conhecidos (hindcast)
        for s in SIGMAS[1:]:
            rm = simular(campo, np.full(N_MC, v["lat0"]), v["lon0"], v["h0"], v["taxa_subida"], v["estouro_m"], w0,
                         h_solo=alvo_h, ruido_vento=s, rng=rng)
            linha[f"conf_s{s:g}"] = _cobertura(rm["lat"], rm["lon"], alvo_lat, alvo_lon, v["lat0"])
        linhas.append(linha)
        trilhas[v["serial"]] = r["trilha"][0][::6, :2].round(4).tolist()
        # vento observado pela sonda × vento GFS no mesmo ponto
        vs = _vento_da_sonda(tel)
        if len(vs):
            ug, vg = campo.amostrar(vs["lat"].to_numpy(), vs["lon"].to_numpy(), vs["alt"].to_numpy())
            ventos.append(vs.assign(u_gfs=ug, v_gfs=vg, serial=v["serial"], regiao=linha["regiao"]))
    df = pd.DataFrame(linhas)
    # baseline de persistência por sítio: deslocamento médio dos OUTROS voos do mesmo sítio
    erros_p = []
    for _, x in df.iterrows():
        outros = df[(df["wmo"] == x["wmo"]) & (df["serial"] != x["serial"])]
        if len(outros) < 2:
            erros_p.append(np.nan)
            continue
        plat = x["lat0"] + (outros["obs_lat"] - outros["lat0"]).mean()
        plon = x["lon0"] + (outros["obs_lon"] - outros["lon0"]).mean()
        _, _, e = GEOD.inv(plon, plat, x["obs_lon"], x["obs_lat"])
        erros_p.append(e / 1000)
    df["erro_persistencia_km"] = erros_p
    vento = pd.concat(ventos, ignore_index=True) if ventos else pd.DataFrame()
    df.to_csv(RES / "validacao_voos.csv", index=False)
    vento.to_parquet(RES / "vento_sonda_vs_gfs.parquet")
    (RES / "trilhas_simuladas.json").write_text(json.dumps(trilhas))
    met = metricas(df, vento)
    (RES / "metricas.json").write_text(json.dumps(met, indent=2, ensure_ascii=False))
    resumo_dados(voos)
    return df, vento, met


def resumo_dados(voos: pd.DataFrame | None = None):
    if voos is None:
        voos = pd.read_parquet(RAIZ / "data" / "processado" / "voos_brasil.parquet")
    n_arq = len(list((RAIZ / "data" / "sondehub_brasil").glob("*.json.gz")))
    val = pd.read_csv(RES / "validacao_voos.csv")
    t = pd.to_datetime(val["lancamento_utc"], format="ISO8601", utc=True)
    r = {"voos_baixados": n_arq, "voos_com_subida_ate_estouro": len(voos),
         "periodo": f"{t.min():%d/%m}–{t.max():%d/%m/%Y}"}
    (RES / "resumo_dados.json").write_text(json.dumps(r, ensure_ascii=False))
    return r


def _res(x: pd.Series) -> dict:
    x = x.dropna()
    if x.empty:
        return {"n": 0}
    return {"n": len(x), "mediana_km": round(float(x.median()), 1), "media_km": round(float(x.mean()), 1),
            "p90_km": round(float(np.percentile(x, 90)), 1)}


def metricas(df: pd.DataFrame, vento: pd.DataFrame) -> dict:
    met = {
        "voos_validados": len(df), "sitios": int(df["wmo"].nunique()),
        "periodo": [df["lancamento_utc"].min(), df["lancamento_utc"].max()],
        "deriva_obs_mediana_km": round(float(df["deriva_obs_km"].median()), 1),
        "simulador_gfs": _res(df["erro_km"]),
        "persistencia_por_sitio": _res(df["erro_persistencia_km"]),
        "erro_relativo_mediano": round(float((df["erro_km"] / df["deriva_obs_km"]).median()), 3),
        "por_regiao": {r: _res(g["erro_km"]) | {"deriva_mediana_km": round(float(g["deriva_obs_km"].median()), 1)}
                       for r, g in df.groupby("regiao")},
        "por_sitio": {f"{s}": _res(g["erro_km"]) | {"regiao": g["regiao"].iloc[0], "deriva_mediana_km": round(float(g["deriva_obs_km"].median()), 1)}
                      for s, g in df.groupby("sitio") if len(g) >= 3},
    }
    # calibração do Monte Carlo
    cal = {}
    for s in SIGMAS[1:]:
        c = df[f"conf_s{s:g}"]
        cal[f"{s:g}"] = {"cobertura50": round(float((c <= 0.5).mean()), 3), "cobertura90": round(float((c <= 0.9).mean()), 3)}
    met["calibracao_ruido_vento"] = cal
    melhor = min(cal, key=lambda k: abs(cal[k]["cobertura50"] - 0.5) + abs(cal[k]["cobertura90"] - 0.9))
    met["ruido_vento_calibrado_ms"] = float(melhor)
    # ruído que leva cada cobertura exatamente ao nominal (interpolação linear entre os níveis testados)
    sg = np.array([float(k) for k in cal])
    for alvo, nome in ((0.5, "cobertura50"), (0.9, "cobertura90")):
        cv = np.array([cal[k][nome] for k in cal])
        met[f"ruido_para_{nome}_nominal_ms"] = round(float(np.interp(alvo, cv, sg)), 2) if cv.min() <= alvo <= cv.max() else None
    # erro do vento GFS por camada (sonda como referência)
    if len(vento):
        vv = vento.assign(km=(vento["alt"] // 2000 * 2).astype(int))
        du, dv = vv["u_gfs"] - vv["u_obs"], vv["v_gfs"] - vv["v_obs"]
        vv = vv.assign(du=du, dv=dv, e2=du**2 + dv**2)
        cam = vv.groupby("km").agg(n=("du", "size"), vies_u=("du", "mean"), vies_v=("dv", "mean"),
                                   rmse_vetorial=("e2", lambda x: float(np.sqrt(x.mean()))),
                                   vel_obs=("u_obs", lambda x: 0.0))
        cam["vel_obs"] = vv.groupby("km").apply(lambda g: float(np.hypot(g["u_obs"], g["v_obs"]).mean()), include_groups=False)
        met["vento_gfs_vs_sonda_por_camada"] = {f"{k}-{k + 2} km": {c: round(float(cam.loc[k, c]), 2) for c in cam.columns}
                                                for k in cam.index if cam.loc[k, "n"] >= 30}
        met["vento_gfs_rmse_vetorial_global_ms"] = round(float(np.sqrt(vv["e2"].mean())), 2)
        met["vento_amostras"] = len(vv)
    return met


def recalcular_metricas():
    """Refaz regiões e métricas a partir dos CSV já gerados (sem rodar as simulações de novo)."""
    df = pd.read_csv(RES / "validacao_voos.csv", dtype={"wmo": str})
    df["regiao"] = [_regiao(a, b, w) for a, b, w in zip(df["lat0"], df["lon0"], df["wmo"])]
    df.to_csv(RES / "validacao_voos.csv", index=False)
    vento = pd.read_parquet(RES / "vento_sonda_vs_gfs.parquet")
    reg = df.set_index("serial")["regiao"]
    vento["regiao"] = vento["serial"].map(reg)
    vento.to_parquet(RES / "vento_sonda_vs_gfs.parquet")
    met = metricas(df, vento)
    (RES / "metricas.json").write_text(json.dumps(met, indent=2, ensure_ascii=False))
    return df, vento, met


if __name__ == "__main__":
    import sys

    if "metricas" in sys.argv:
        df, vento, met = recalcular_metricas()
    else:
        df, vento, met = rodar(int(sys.argv[1]) if len(sys.argv) > 1 else None)
    print(df[["serial", "sitio", "regiao", "deriva_obs_km", "erro_km", "erro_persistencia_km"]].round(1).to_string())
    print(json.dumps(met, indent=1, ensure_ascii=False))
