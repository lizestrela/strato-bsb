"""Carrega campos de vento (GFS e ERA5) já recortados para a região do DF."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np

from .fisica import CampoVento, isa_altitude

RAIZ = Path(__file__).resolve().parents[2]


def campo_gfs(ciclo: dt.datetime, pasta: str = "gfs", fhora: int = 0) -> CampoVento:
    """Campo GFS salvo por dados.py. pasta: 'gfs' (caixa do DF) ou 'gfs_brasil'; fhora: antecedência (h)."""
    nome = f"gfs_{ciclo:%Y%m%d%H}.npz" if fhora == 0 else f"gfs_{ciclo:%Y%m%d%H}_f{fhora:03d}.npz"
    d = np.load(RAIZ / "data" / pasta / nome)
    return CampoVento(d["lat"].astype(float), d["lon"].astype(float), d["gh"].astype(float), d["u"].astype(float), d["v"].astype(float))


def orografia(pasta: str = "gfs_brasil"):
    """Função (lat, lon) -> altitude do terreno (m) a partir da orografia do GFS (0,25°), interpolação bilinear."""
    from scipy.interpolate import RegularGridInterpolator

    arq = min((RAIZ / "data" / pasta).glob("gfs_*.npz"))
    d = np.load(arq)
    lat, lon, z = d["lat"].astype(float), d["lon"].astype(float), d["orog"].astype(float)
    if lat[0] > lat[-1]:
        lat, z = lat[::-1], z[::-1]
    f = RegularGridInterpolator((lat, lon), z, bounds_error=False, fill_value=None)

    def h(la, lo):
        return float(f([[la, lo]])[0])

    return h


def ciclo_mais_proximo(t: dt.datetime, horas=(0, 12)) -> dt.datetime:
    t = t.replace(tzinfo=None)
    cands = []
    base = dt.datetime(t.year, t.month, t.day)
    for k in (-1, 0, 1):
        for h in horas:
            cands.append(base + dt.timedelta(days=k, hours=h))
    return min(cands, key=lambda c: abs((c - t).total_seconds()))


def _grade_era5():
    p = RAIZ / "data" / "era5"
    return np.load(p / "lat.npy"), np.load(p / "lon.npy"), np.load(p / "niveis_hpa.npy")


def campo_era5(dia: dt.date, hora: int = 12) -> CampoVento:
    lat, lon, niveis = _grade_era5()
    d = np.load(RAIZ / "data" / "era5" / f"era5_{dia:%Y%m%d}{hora:02d}.npz")
    return CampoVento(lat.astype(float), lon.astype(float), isa_altitude(niveis), d["u"].astype(float), d["v"].astype(float))


def dias_era5(ano: int, mes: int | None = None) -> list[dt.date]:
    out = []
    for f in sorted((RAIZ / "data" / "era5").glob(f"era5_{ano}*.npz")):
        d = dt.datetime.strptime(f.stem[5:13], "%Y%m%d").date()
        if mes is None or d.month == mes:
            out.append(d)
    return out


def campo_era5_media_mensal(ano: int, mes: int, hora: int = 12) -> CampoVento:
    lat, lon, niveis = _grade_era5()
    us, vs = [], []
    for d in dias_era5(ano, mes):
        z = np.load(RAIZ / "data" / "era5" / f"era5_{d:%Y%m%d}{hora:02d}.npz")
        us.append(z["u"])
        vs.append(z["v"])
    return CampoVento(lat.astype(float), lon.astype(float), isa_altitude(niveis),
                      np.mean(us, axis=0).astype(float), np.mean(vs, axis=0).astype(float))
