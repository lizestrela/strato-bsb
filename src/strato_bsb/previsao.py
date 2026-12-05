"""Previsão operacional: onde um balão lançado da UnB (campus Darcy Ribeiro) nos próximos dias deve pousar (vento de previsão GFS/NOAA).

Roda todo dia no GitHub Actions (.github/workflows/previsao.yml) e grava results/previsao/ultima.json.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import requests

from .climatologia import BALAO, SITIO_PADRAO, SITIOS, _amostrar_params
from .dados import GFS_URL, _gfs_um_ciclo
from .fisica import CampoVento, simular
from .risco import indicadores_pousos

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results" / "previsao"
# Ruído de vento (m/s) que calibra as regiões de 50/90% em função da antecedência (validacao.antecedencia, 19 voos)
RUIDO_POR_ANTECEDENCIA = {0: 1.0, 24: 1.0, 48: 1.5, 72: 1.5, 96: 1.5, 120: 2.0}


def ruido_vento(horas: float) -> float:
    arq = RAIZ / "results" / "validacao" / "antecedencia.json"
    tab = RUIDO_POR_ANTECEDENCIA
    if arq.exists():
        tab = {int(k): v["ruido_calibrado_ms"] for k, v in json.loads(arq.read_text()).items()}
    x = sorted(tab)
    return float(np.interp(horas, x, [tab[k] for k in x]))


def ultimo_ciclo_disponivel(agora: dt.datetime | None = None) -> dt.datetime:
    agora = agora or dt.datetime.now(dt.UTC).replace(tzinfo=None)
    c = agora.replace(minute=0, second=0, microsecond=0)
    c -= dt.timedelta(hours=c.hour % 6)
    for _ in range(8):
        url = GFS_URL.format(d=c, f=72) + ".idx"
        if requests.head(url, timeout=30).status_code == 200:
            return c
        c -= dt.timedelta(hours=6)
    raise RuntimeError("nenhum ciclo GFS recente encontrado")


def elipse(lats, lons, lat0, lon0, nivel):
    """Elipse de covariância (em lat/lon) que contém ~nivel da nuvem de pousos."""
    from scipy.stats import chi2

    kx = 111.32 * np.cos(np.radians(lat0))
    x = (lons - lon0) * kx
    y = (lats - lat0) * 110.57
    c = np.cov(x, y)
    mx, my = x.mean(), y.mean()
    val, vec = np.linalg.eigh(c)
    s = np.sqrt(chi2.ppf(nivel, 2))
    t = np.linspace(0, 2 * np.pi, 72)
    pts = (vec @ (np.sqrt(np.maximum(val, 1e-9))[:, None] * s * np.vstack([np.cos(t), np.sin(t)]))).T
    return [[float(lon0 + (mx + p[0]) / kx), float(lat0 + (my + p[1]) / 110.57)] for p in pts]


def rodar(n: int = 300, dias: int = 3, sitio: str = SITIO_PADRAO):
    RES.mkdir(parents=True, exist_ok=True)
    s = SITIOS[sitio]
    ciclo = ultimo_ciclo_disponivel()
    rng = np.random.default_rng(7)
    saidas = []
    alvo = (ciclo + dt.timedelta(hours=6)).replace(hour=12)
    if alvo <= ciclo:
        alvo += dt.timedelta(days=1)
    tmp = RAIZ / "data" / "gfs_previsao"
    for k in range(dias):
        t = alvo + dt.timedelta(days=k)
        fh = int((t - ciclo).total_seconds() // 3600)
        arq = _gfs_um_ciclo(ciclo, fh, pasta=tmp)
        d = np.load(arq)
        campo = CampoVento(d["lat"].astype(float), d["lon"].astype(float), d["gh"].astype(float),
                           d["u"].astype(float), d["v"].astype(float))
        sub, est, w0 = _amostrar_params(n, rng)
        sigma = ruido_vento(fh)
        r = simular(campo, np.full(n, s["lat"]), s["lon"], s["h0"], sub, est, w0, h_solo=BALAO["h_solo"],
                    ruido_vento=sigma, rng=rng)
        from pyproj import Geod

        az, _, dist = Geod(ellps="WGS84").inv(np.full(n, s["lon"]), np.full(n, s["lat"]), r["lon"], r["lat"])
        saidas.append({
            "lancamento_utc": t.isoformat() + "Z", "ciclo_gfs": ciclo.isoformat() + "Z", "horas_previsao": fh, "ruido_vento_ms": round(sigma, 2),
            "pouso_medio": [float(r["lon"].mean()), float(r["lat"].mean())],
            "distancia_mediana_km": round(float(np.median(dist) / 1000), 1),
            "direcao_media_graus": round(float(np.degrees(np.arctan2(np.sin(np.radians(az)).mean(), np.cos(np.radians(az)).mean())) % 360), 0),
            "elipse50": elipse(r["lat"], r["lon"], s["lat"], s["lon"], 0.5),
            "elipse90": elipse(r["lat"], r["lon"], s["lat"], s["lon"], 0.9),
            "risco": indicadores_pousos(r["lat"], r["lon"]),
            "pousos_amostra": [[round(float(a), 4), round(float(b), 4)] for a, b in zip(r["lon"][:150], r["lat"][:150])],
        })
    out = {"gerado_em_utc": dt.datetime.now(dt.UTC).isoformat(), "sitio": s, "balao": BALAO, "previsoes": saidas}
    (RES / "ultima.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    o = rodar()
    for p in o["previsoes"]:
        print(p["lancamento_utc"], p["distancia_mediana_km"], p["direcao_media_graus"])
