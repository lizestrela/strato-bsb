"""Radiossondagens oficiais de Brasília (estação 83378) do arquivo IGRA v2 (NOAA/NCEI).

O IGRA traz, para cada lançamento (00 e 12 UTC), o perfil vertical de pressão, altura geopotencial,
temperatura e vento medidos pela sonda. Não traz a posição GNSS (isso vem do SondeHub), mas traz
milhares de perfis de vento observados — usados aqui para:
  * medir o erro do vento das reanálises/previsões por camada (base para calibrar o Monte Carlo);
  * obter a distribuição real de altitudes de estouro (topo da sondagem) por mês;
  * treinar a correção estatística do vento (módulo ml.py).

Formato: https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/doc/igra2-data-format.txt
"""
from __future__ import annotations

import datetime as dt
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
PASTA = RAIZ / "data" / "igra"
URL_POR = "https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/BRM00083378-data.txt.zip"
URL_Y2D = "https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-y2d/BRM00083378-data-beg2026.txt.zip"


def baixar() -> list[Path]:
    from .dados import _get

    PASTA.mkdir(parents=True, exist_ok=True)
    saida = []
    for nome, url in (("por", URL_POR), ("y2d", URL_Y2D)):
        destino = PASTA / f"{nome}.zip"
        if not destino.exists():
            destino.write_bytes(_get(url).content)
        saida.append(destino)
    return saida


def _num(s: str) -> float:
    s = s.strip()
    if not s:
        return np.nan
    v = int(s)
    return np.nan if v in (-9999, -8888) else float(v)


def _linhas():
    """Itera as linhas dos dois arquivos (período completo + ano corrente), sem duplicar sondagens."""
    vistos = set()
    for nome in ("por", "y2d"):
        z = PASTA / f"{nome}.zip"
        if not z.exists():
            continue
        with zipfile.ZipFile(z) as zf, zf.open(zf.namelist()[0]) as f:
            pular = False
            for raw in f:
                ln = raw.decode("ascii", "replace").rstrip("\n")
                if ln.startswith("#"):
                    chave = ln[13:26]
                    pular = chave in vistos
                    vistos.add(chave)
                if not pular:
                    yield ln


def ler(ano_min: int = 2013) -> pd.DataFrame:
    """Lê todas as sondagens desde ano_min. Retorna um DataFrame longo (uma linha por nível com vento)."""
    regs = []
    cab = None
    for ln in _linhas():
        if ln.startswith("#"):
            ano = int(ln[13:17])
            if ano < ano_min:
                cab = None
                continue
            hora = int(ln[24:26])
            rel = ln[27:31].strip()
            cab = {
                "lancamento": dt.datetime(ano, int(ln[18:20]), int(ln[21:23]), hora if hora != 99 else 0),
                "reltime": rel,
            }
            continue
        if cab is None:
            continue
        p = _num(ln[9:15])
        if np.isnan(p):
            continue
        regs.append((cab["lancamento"], int(ln[0:2]), p / 100.0, _num(ln[16:21]), _num(ln[22:27]) / 10,
                     _num(ln[40:45]), _num(ln[46:51]) / 10))
    df = pd.DataFrame(regs, columns=["lancamento", "tipo", "p_hpa", "gph_m", "temp_c", "wdir", "wspd"])
    return df


def perfis(df: pd.DataFrame) -> pd.DataFrame:
    """Completa a altura de todos os níveis (interpolação em ln p entre os níveis com altura medida),
    converte o vento para u, v e mantém só os níveis com vento válido."""
    from .fisica import uv_de_vel_dir

    out = []
    for t, g in df.groupby("lancamento", sort=True):
        g = g.sort_values("p_hpa", ascending=False)
        ok = g["gph_m"].notna()
        if ok.sum() < 3:
            continue
        lp = np.log(g["p_hpa"].to_numpy())
        z = np.interp(-lp, -lp[ok.to_numpy()], g.loc[ok, "gph_m"].to_numpy(), left=np.nan, right=np.nan)
        g = g.assign(z_m=z)
        g = g[g["wspd"].notna() & g["wdir"].notna() & g["z_m"].notna()]
        if len(g) < 5:
            continue
        u, v = uv_de_vel_dir(g["wspd"].to_numpy(), g["wdir"].to_numpy())
        out.append(g.assign(u=u, v=v)[["lancamento", "p_hpa", "z_m", "u", "v", "wspd", "wdir"]])
    return pd.concat(out, ignore_index=True)


def resumo_sondagens(df: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por sondagem: topo atingido (proxy da altitude de estouro) e número de níveis."""
    g = df.groupby("lancamento")
    r = pd.DataFrame({
        "p_topo_hpa": g["p_hpa"].min(),
        "z_topo_m": g["gph_m"].max(),
        "n_niveis": g.size(),
    }).reset_index()
    from .fisica import isa_altitude

    sem_z = r["z_topo_m"].isna()
    r.loc[sem_z, "z_topo_m"] = isa_altitude(r.loc[sem_z, "p_topo_hpa"].to_numpy())
    # altura aproximada do topo pela pressão (mais completa que a altura, que só existe nos níveis padrão)
    r["z_topo_isa_m"] = isa_altitude(r["p_topo_hpa"].to_numpy())
    r["mes"] = r["lancamento"].dt.month
    r["ano"] = r["lancamento"].dt.year
    r["hora"] = r["lancamento"].dt.hour
    return r


def processar() -> tuple[pd.DataFrame, pd.DataFrame]:
    baixar()
    bruto = ler()
    pf = perfis(bruto)
    rs = resumo_sondagens(bruto)
    saida = RAIZ / "data" / "processado"
    saida.mkdir(parents=True, exist_ok=True)
    pf.to_parquet(saida / "igra_perfis.parquet")
    rs.to_parquet(saida / "igra_sondagens.parquet")
    resumo = {"estacao": "BRM00083378 (Brasília)", "sondagens": len(rs), "niveis_com_vento": len(pf),
              "inicio": str(rs["lancamento"].min().date()), "fim": str(rs["lancamento"].max().date()),
              "topo_mediano_km_por_ano": {int(a): round(float(v) / 1000, 1) for a, v in rs.groupby("ano")["z_topo_isa_m"].median().items()}}
    (RAIZ / "results").mkdir(exist_ok=True)
    (RAIZ / "results" / "igra_resumo.json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False))
    return pf, rs


if __name__ == "__main__":
    pf, rs = processar()
    print(len(rs), "sondagens;", len(pf), "níveis com vento")
    print(rs.groupby("ano")[["z_topo_isa_m"]].describe().round(0))
