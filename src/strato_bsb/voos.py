"""Leitura, limpeza e segmentação dos voos de radiossonda (telemetria GNSS do SondeHub)."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Geod

from .fisica import RHO0, isa_densidade

GEOD = Geod(ellps="WGS84")
RAIZ = Path(__file__).resolve().parents[2]


def ler_telemetria(arquivo: Path) -> pd.DataFrame:
    frames = json.loads(gzip.decompress(arquivo.read_bytes()))
    df = pd.DataFrame(frames)
    df["datetime"] = pd.to_datetime(df["datetime"], utc=True, format="ISO8601")
    cols = [c for c in ("datetime", "lat", "lon", "alt", "vel_v", "vel_h", "heading", "sats", "frame") if c in df]
    df = df[cols].dropna(subset=["lat", "lon", "alt"])
    df = df.sort_values("datetime").drop_duplicates("datetime")  # vários receptores = frames repetidos
    if "sats" in df:
        df = df[(df["sats"].isna()) | (df["sats"] >= 4)]
    # remove saltos impossíveis
    dtt = df["datetime"].diff().dt.total_seconds().to_numpy()
    _, _, d = GEOD.inv(df["lon"].shift().bfill().to_numpy(), df["lat"].shift().bfill().to_numpy(),
                       df["lon"].to_numpy(), df["lat"].to_numpy())
    vh = np.where(dtt > 0, d / np.where(dtt > 0, dtt, 1), 0)
    vz = np.where(dtt > 0, df["alt"].diff().fillna(0).to_numpy() / np.where(dtt > 0, dtt, 1), 0)
    ok = (vh < 150) & (np.abs(vz) < 60)
    return df[ok].reset_index(drop=True)


def _recortar(df: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Remove quadros antes do lançamento (sonda parada no solo) e depois do pouso
    (sonda no chão ou sendo carregada). Retorna (voo, pousou_detectado)."""
    alt = df["alt"].to_numpy()
    sobe = np.nonzero(alt > alt[0] + 50)[0]
    i0 = max(int(sobe[0]) - 1, 0) if len(sobe) else 0
    df = df.iloc[i0:].reset_index(drop=True)
    alt = df["alt"].to_numpy()
    t = (df["datetime"] - df["datetime"].iloc[0]).dt.total_seconds().to_numpy()
    ib = int(np.argmax(alt))
    for j in range(ib + 1, len(df)):
        if alt[j] < 2500:
            k = np.searchsorted(t, t[j] + 60)
            if k < len(df) and abs(alt[k] - alt[j]) < 30:
                return df.iloc[: j + 1].reset_index(drop=True), True
    return df, False


def resumir_voo(df: pd.DataFrame, serial: str, h_solo_padrao: float = 1050.0, h_solo_fn=None) -> dict | None:
    """Resume um voo. h_solo_fn(lat, lon) -> altitude do terreno (m); se ausente usa h_solo_padrao."""
    if len(df) < 200:
        return None
    df, pousou = _recortar(df)
    t = (df["datetime"] - df["datetime"].iloc[0]).dt.total_seconds().to_numpy()
    alt = df["alt"].to_numpy()
    ib = int(np.argmax(alt))
    estouro = float(alt[ib])
    if estouro < 15000 or ib < 50:
        return None
    lanc = df.iloc[0]
    h0 = float(alt[0])
    sub = float(np.polyfit(t[: ib + 1], alt[: ib + 1], 1)[0])  # taxa média de subida
    desc = df.iloc[ib + 1:]
    tem_descida = len(desc) > 30
    w0 = np.nan
    if tem_descida:
        ad = desc["alt"].to_numpy()
        td = t[ib + 1:]
        estimativas = []
        for base in range(2000, 10000, 1000):  # regressão por faixa de 1 km (robusta ao ruído de 1 Hz)
            m = (ad >= base) & (ad < base + 1000)
            if m.sum() > 20 and np.ptp(td[m]) > 30:
                taxa = -np.polyfit(td[m], ad[m], 1)[0]
                if taxa > 0:
                    estimativas.append(taxa * np.sqrt(isa_densidade(base + 500) / RHO0))
        if estimativas:
            w0 = float(np.median(estimativas))
    ult = df.iloc[-1]
    alt_ult = float(ult["alt"])
    if pousou:
        h_solo = alt_ult
    elif h_solo_fn is not None:
        h_solo = float(h_solo_fn(float(ult["lat"]), float(ult["lon"])))
    else:
        h_solo = h_solo_padrao
    pouso_lat, pouso_lon = float(ult["lat"]), float(ult["lon"])
    if tem_descida and not pousou and alt_ult > h_solo:
        # extrapola os últimos ~60 s de descida até o solo
        ult60 = df[df["datetime"] >= ult["datetime"] - pd.Timedelta(seconds=60)]
        dts = (ult60["datetime"].iloc[-1] - ult60["datetime"].iloc[0]).total_seconds()
        if dts > 10:
            az, _, dist = GEOD.inv(ult60["lon"].iloc[0], ult60["lat"].iloc[0], ult60["lon"].iloc[-1], ult60["lat"].iloc[-1])
            vh = dist / dts
            vzz = (ult60["alt"].iloc[0] - ult60["alt"].iloc[-1]) / dts
            if vzz > 0.5:
                pouso_lon, pouso_lat, _ = GEOD.fwd(pouso_lon, pouso_lat, az, vh * (alt_ult - h_solo) / vzz)
    _, _, dist_total = GEOD.inv(lanc["lon"], lanc["lat"], pouso_lon, pouso_lat)
    return {
        "serial": serial,
        "lancamento_utc": lanc["datetime"],
        "lat0": float(lanc["lat"]), "lon0": float(lanc["lon"]), "h0": h0,
        "taxa_subida": sub, "estouro_m": estouro, "w0": w0,
        "duracao_min": float(t[-1] / 60), "n_frames": len(df),
        "ultimo_alt_m": alt_ult, "h_solo": h_solo, "pouso_detectado": pousou,
        "pouso_lat": pouso_lat, "pouso_lon": pouso_lon,
        "deriva_km": dist_total / 1000,
        "tem_descida": tem_descida,
        "pouso_confiavel": bool(tem_descida and (pousou or (alt_ult - h_solo) < 1500) and not np.isnan(w0)),
        "_df": df,
    }


def processar_todos(origem: str = "sondehub", nome: str = "voos", h_solo_fn=None) -> pd.DataFrame:
    """Processa todos os arquivos de data/<origem>; grava data/processado/<nome>.parquet e a telemetria limpa."""
    pasta = RAIZ / "data" / origem
    saida = RAIZ / "data" / "processado" / ("telemetria" if nome == "voos" else f"telemetria_{nome}")
    saida.mkdir(parents=True, exist_ok=True)
    linhas = []
    for f in sorted(pasta.glob("*.json.gz")):
        try:
            df = ler_telemetria(f)
        except (ValueError, KeyError):
            continue
        if df.empty:
            continue
        r = resumir_voo(df, f.name.split(".")[0], h_solo_fn=h_solo_fn)
        if r:
            dfr = r.pop("_df")
            linhas.append(r)
            dfr.to_parquet(saida / f"{r['serial']}.parquet")
    voos = pd.DataFrame(linhas).sort_values("lancamento_utc").reset_index(drop=True)
    voos.to_parquet(RAIZ / "data" / "processado" / f"{nome}.parquet")
    return voos


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    v = processar_todos()
    print(v[["serial", "lancamento_utc", "lat0", "lon0", "h0", "taxa_subida", "estouro_m", "w0", "ultimo_alt_m", "pouso_detectado", "deriva_km", "pouso_confiavel"]].to_string(float_format=lambda x: f"{x:.2f}"))
