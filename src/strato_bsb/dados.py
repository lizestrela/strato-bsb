"""Download e preparo dos dados: voos SondeHub, GFS (validação) e ERA5 (climatologia)."""
from __future__ import annotations

import datetime as dt
import gzip
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "data"

# Caixa de interesse (graus): cobre Brasília/DF com folga para a deriva dos balões
LAT_N, LAT_S = -11.0, -21.0
LON_O, LON_L = -53.0, -43.0

SESSAO = requests.Session()
SESSAO.headers["User-Agent"] = "strato-bsb (projeto academico FTL Brasil 2026; github.com/lizestrela/strato-bsb)"


def _get(url: str, **kw) -> requests.Response:
    for tentativa in range(5):
        try:
            r = SESSAO.get(url, timeout=120, **kw)
            if r.status_code in (200, 206):
                return r
            if r.status_code == 404:
                r.raise_for_status()
        except requests.RequestException:
            if tentativa == 4:
                raise
        time.sleep(2 ** tentativa)
    r.raise_for_status()
    return r


# ----------------------------------------------------------------------------- SondeHub
def baixar_sondehub(lat: float = -15.87, lon: float = -47.93, raio_m: int = 150_000) -> list[str]:
    """Lista as sondas recentes perto de Brasília e baixa a telemetria completa de cada uma."""
    pasta = DADOS / "sondehub"
    pasta.mkdir(parents=True, exist_ok=True)
    r = _get("https://api.v2.sondehub.org/sondes", params={"lat": lat, "lon": lon, "distance": raio_m, "last": 31_536_000})
    sondas = r.json()
    (pasta / "indice.json").write_text(json.dumps(sondas))
    seriais = sorted(sondas)
    for s in seriais:
        destino = pasta / f"{s}.json.gz"
        if destino.exists():
            continue
        dados = _get(f"https://api.v2.sondehub.org/sonde/{s}").content
        destino.write_bytes(gzip.compress(dados))
        time.sleep(0.5)  # gentileza com a API mantida por voluntarios
    return seriais


# ----------------------------------------------------------------------------- GFS (analise f000)
GFS_URL = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d:%Y%m%d}/{d:%H}/atmos/gfs.t{d:%H}z.pgrb2.0p25.f{f:03d}"


def _gfs_um_ciclo(ciclo: dt.datetime, fhora: int = 0, pasta: Path | None = None) -> Path | None:
    pasta = pasta or DADOS / "gfs"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / (f"gfs_{ciclo:%Y%m%d%H}.npz" if fhora == 0 else f"gfs_{ciclo:%Y%m%d%H}_f{fhora:03d}.npz")
    if destino.exists():
        return destino
    import xarray as xr

    base = GFS_URL.format(d=ciclo, f=fhora)
    idx = _get(base + ".idx").text.splitlines()
    linhas = [ln.split(":") for ln in idx]
    partes = []
    for i, ln in enumerate(linhas):
        if ln[3] in ("UGRD", "VGRD", "HGT") and ln[4].endswith(" mb") and ln[5] in ("anl", f"{fhora} hour fcst"):
            ini = int(ln[1])
            fim = int(linhas[i + 1][1]) - 1 if i + 1 < len(linhas) else ""
            partes.append((ini, fim))
    bruto = b"".join(_get(base, headers={"Range": f"bytes={a}-{b}"}).content for a, b in partes)
    tmp = pasta / f"_tmp_{ciclo:%Y%m%d%H}_{fhora}.grib2"
    tmp.write_bytes(bruto)
    saida = {}
    for nome, curto in (("UGRD", "u"), ("VGRD", "v"), ("HGT", "gh")):
        ds = xr.open_dataset(tmp, engine="cfgrib", backend_kwargs={
            "filter_by_keys": {"typeOfLevel": "isobaricInhPa", "shortName": curto}, "indexpath": ""})
        da = ds[curto].sel(latitude=slice(LAT_N, LAT_S), longitude=slice(LON_O % 360, LON_L % 360))
        saida[curto] = da.values.astype("float32")
        saida["nivel_hpa"] = ds["isobaricInhPa"].values.astype("float32")
        saida["lat"] = da.latitude.values
        saida["lon"] = da.longitude.values - 360.0
    tmp.unlink()
    np.savez_compressed(destino, **saida)
    return destino


def baixar_gfs(inicio: dt.datetime, fim: dt.datetime, horas=(0, 12)) -> None:
    ciclos = []
    d = inicio
    while d <= fim:
        if d.hour in horas:
            ciclos.append(d)
        d += dt.timedelta(hours=6)
    with ThreadPoolExecutor(3) as ex:
        for c, p in zip(ciclos, ex.map(_gfs_um_ciclo, ciclos)):
            print("GFS", c, p, flush=True)


# ----------------------------------------------------------------------------- ERA5 (ARCO, Google)
ARCO = "https://storage.googleapis.com/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"


def _era5_chunk(var: str, quando: dt.datetime):
    import numcodecs

    i = int((quando - dt.datetime(1900, 1, 1)).total_seconds() // 3600)
    bruto = _get(f"{ARCO}/{var}/{i}.0.0.0").content
    arr = np.frombuffer(numcodecs.Blosc().decode(bruto), dtype="<f4").reshape(37, 721, 1440)
    ilat = slice(round((90 - LAT_N) / 0.25), round((90 - LAT_S) / 0.25) + 1)
    ilon = slice(round((LON_O % 360) / 0.25), round((LON_L % 360) / 0.25) + 1)
    return arr[:, ilat, ilon].copy()


def baixar_era5(inicio: dt.date, fim: dt.date, hora: int = 12) -> None:
    pasta = DADOS / "era5"
    pasta.mkdir(parents=True, exist_ok=True)
    meta = _get(f"{ARCO}/.zmetadata").json()["metadata"]
    niveis = np.frombuffer(
        __import__("numcodecs").Blosc().decode(_get(f"{ARCO}/level/0").content), dtype="<i8")
    np.save(pasta / "niveis_hpa.npy", niveis.astype("float32"))
    lat = 90 - 0.25 * np.arange(round((90 - LAT_N) / 0.25), round((90 - LAT_S) / 0.25) + 1)
    lon = 0.25 * np.arange(round((LON_O % 360) / 0.25), round((LON_L % 360) / 0.25) + 1) - 360
    np.save(pasta / "lat.npy", lat)
    np.save(pasta / "lon.npy", lon)
    del meta
    dias = [inicio + dt.timedelta(days=k) for k in range((fim - inicio).days + 1)]

    def um_dia(dia):
        destino = pasta / f"era5_{dia:%Y%m%d}{hora:02d}.npz"
        if destino.exists():
            return destino
        q = dt.datetime(dia.year, dia.month, dia.day, hora)
        u = _era5_chunk("u_component_of_wind", q)
        v = _era5_chunk("v_component_of_wind", q)
        np.savez_compressed(destino, u=u, v=v)
        return destino

    with ThreadPoolExecutor(4) as ex:
        for dia, p in zip(dias, ex.map(um_dia, dias)):
            if dia.day == 1:
                print("ERA5", dia, p, flush=True)


if __name__ == "__main__":
    import sys

    alvo = sys.argv[1]
    if alvo == "sondehub":
        print(baixar_sondehub())
    elif alvo == "gfs":
        baixar_gfs(dt.datetime(2026, 11, 22, 0), dt.datetime(2026, 12, 1, 12))
    elif alvo == "era5":
        baixar_era5(dt.date(int(sys.argv[2]), 1, 1), dt.date(int(sys.argv[2]), 12, 31))
