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
def baixar_sondehub(lat: float = -15.87, lon: float = -47.93, raio_m: int = 150_000, pasta: Path | None = None,
                    paralelo: int = 1) -> list[str]:
    """Lista as sondas recentes num raio (padrão: Brasília) e baixa a telemetria completa de cada uma."""
    pasta = pasta or DADOS / "sondehub"
    pasta.mkdir(parents=True, exist_ok=True)
    r = _get("https://api.v2.sondehub.org/sondes", params={"lat": lat, "lon": lon, "distance": raio_m, "last": 31_536_000})
    sondas = r.json()
    (pasta / "indice.json").write_text(json.dumps(sondas))
    seriais = sorted(sondas)

    def um(s):
        destino = pasta / f"{s}.json.gz"
        if not destino.exists():
            dados = _get(f"https://api.v2.sondehub.org/sonde/{s}").content
            destino.write_bytes(gzip.compress(dados))
            time.sleep(0.5)  # gentileza com a API mantida por voluntarios
        return s

    with ThreadPoolExecutor(paralelo) as ex:
        list(ex.map(um, seriais))
    return seriais


# ----------------------------------------------------------------------------- GFS (analise f000)
GFS_URL = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d:%Y%m%d}/{d:%H}/atmos/gfs.t{d:%H}z.pgrb2.0p25.f{f:03d}"


def _gfs_um_ciclo(ciclo: dt.datetime, fhora: int = 0, pasta: Path | None = None,
                  caixa: tuple[float, float, float, float] | None = None,
                  variaveis: tuple[str, ...] = ("UGRD", "VGRD", "HGT")) -> Path | None:
    lat_n, lat_s, lon_o, lon_l = caixa or (LAT_N, LAT_S, LON_O, LON_L)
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
        nivel_ok = ln[4].endswith(" mb") or (ln[3] == "HGT" and ln[4] == "surface")
        if ln[3] in variaveis and nivel_ok and ln[5] in ("anl", f"{fhora} hour fcst"):
            ini = int(ln[1])
            fim = int(linhas[i + 1][1]) - 1 if i + 1 < len(linhas) else ""
            # mensagens vizinhas (ex.: UGRD e VGRD do mesmo nível) viram uma única requisição
            if partes and partes[-1][1] != "" and partes[-1][1] + 1 == ini:
                partes[-1] = (partes[-1][0], fim)
            else:
                partes.append((ini, fim))
    with ThreadPoolExecutor(8) as ex:  # faixas de bytes baixadas em paralelo (a latência domina)
        bruto = b"".join(ex.map(lambda ab: _get(base, headers={"Range": f"bytes={ab[0]}-{ab[1]}"}).content, partes))
    tmp = pasta / f"_tmp_{ciclo:%Y%m%d%H}_{fhora}.grib2"
    tmp.write_bytes(bruto)
    saida = {}
    for nome, curto in (("UGRD", "u"), ("VGRD", "v"), ("HGT", "gh")):
        if nome not in variaveis:
            continue
        ds = xr.open_dataset(tmp, engine="cfgrib", backend_kwargs={
            "filter_by_keys": {"typeOfLevel": "isobaricInhPa", "shortName": curto}, "indexpath": ""})
        da = ds[curto].sel(latitude=slice(lat_n, lat_s), longitude=slice(lon_o % 360, lon_l % 360))
        saida[curto] = da.values.astype("float32")
        saida["nivel_hpa"] = ds["isobaricInhPa"].values.astype("float32")
        saida["lat"] = da.latitude.values
        saida["lon"] = da.longitude.values - 360.0
    try:
        sup = xr.open_dataset(tmp, engine="cfgrib", backend_kwargs={
            "filter_by_keys": {"typeOfLevel": "surface", "shortName": "orog"}, "indexpath": ""})
        nome = next(iter(sup.data_vars))
        saida["orog"] = sup[nome].sel(latitude=slice(lat_n, lat_s), longitude=slice(lon_o % 360, lon_l % 360)).values.astype("float32")
    except Exception as e:  # noqa: BLE001 - a orografia é opcional
        print("sem orografia:", e)
    tmp.unlink()
    np.savez_compressed(destino, **saida)
    return destino


def baixar_gfs(inicio: dt.datetime, fim: dt.datetime, horas=(0, 12), pasta: Path | None = None, caixa=None) -> None:
    ciclos = []
    d = inicio
    while d <= fim:
        if d.hour in horas:
            ciclos.append(d)
        d += dt.timedelta(hours=6)
    with ThreadPoolExecutor(3) as ex:
        for c, p in zip(ciclos, ex.map(lambda c: _gfs_um_ciclo(c, 0, pasta, caixa), ciclos)):
            print("GFS", c, p, flush=True)


def baixar_gfs_antecedencia() -> None:
    """Previsões GFS de 24 a 120 h válidas nos horários dos voos de Brasília (erro × antecedência)."""
    import pandas as pd

    voos = pd.read_parquet(DADOS / "processado" / "voos.parquet")
    tarefas = set()
    for t in voos["lancamento_utc"]:
        t = t.tz_convert(None).to_pydatetime()
        valido = min((t.replace(hour=h, minute=0, second=0, microsecond=0) + dt.timedelta(days=k)
                      for k in (-1, 0, 1) for h in (0, 12)), key=lambda c: abs((c - t).total_seconds()))
        for lead in (24, 48, 72, 96, 120):
            tarefas.add((valido - dt.timedelta(hours=lead), lead))
    tarefas = sorted(tarefas)
    with ThreadPoolExecutor(4) as ex:
        for (c, f), p in zip(tarefas, ex.map(lambda cf: _gfs_um_ciclo(cf[0], cf[1], DADOS / "gfs_antecedencia"), tarefas)):
            print("GFS", c, f, p, flush=True)


def baixar_gfs_mos(lead: int = 48) -> None:
    """Previsões GFS de 48 h válidas às 12 UTC (2025–2026) numa caixa em torno de Brasília: base do ML (ml.py)."""
    ini, fim = dt.datetime(2025, 1, 1, 12), dt.datetime(2026, 11, 30, 12)
    tarefas = []
    t = ini
    while t <= fim:
        tarefas.append(t - dt.timedelta(hours=lead))
        t += dt.timedelta(days=1)
    cx = (-13.0, -19.0, -51.0, -45.0)

    def um(c):
        try:
            return _gfs_um_ciclo(c, lead, DADOS / "gfs_mos", cx, ("UGRD", "VGRD"))
        except Exception as e:  # noqa: BLE001 - ciclo ausente no arquivo da NOAA
            return f"falhou: {e}"

    with ThreadPoolExecutor(4) as ex:
        for c, p in zip(tarefas, ex.map(um, tarefas)):
            if c.day == 1:
                print("GFS MOS", c, p, flush=True)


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
    elif alvo == "sondehub_brasil":
        print(len(baixar_sondehub(-15.0, -52.0, 3_000_000, DADOS / "sondehub_brasil", paralelo=3)))
    elif alvo == "gfs_brasil":
        baixar_gfs(dt.datetime(2026, 11, 22, 0), dt.datetime(2026, 12, 1, 12), pasta=DADOS / "gfs_brasil",
                   caixa=(8.0, -38.0, -78.0, -32.0))
    elif alvo == "gfs_antecedencia":
        baixar_gfs_antecedencia()
    elif alvo == "gfs_mos":
        baixar_gfs_mos()
    elif alvo == "era5":  # era5 <ano_ini> [ano_fim] [hora]
        a0 = int(sys.argv[2])
        a1 = int(sys.argv[3]) if len(sys.argv) > 3 else a0
        hora = int(sys.argv[4]) if len(sys.argv) > 4 else 12
        for ano in range(a0, a1 + 1):
            fim = min(dt.date(ano, 12, 31), dt.date(2026, 11, 23))  # ERA5T disponível até ~5 dias atrás
            baixar_era5(dt.date(ano, 1, 1), fim, hora=hora)
