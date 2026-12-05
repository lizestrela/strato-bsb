"""Camada SIG: risco e facilidade de recuperação nos pontos de pouso, em hexágonos H3.

Cruza a probabilidade de pouso (climatologia Monte Carlo com ERA5) com camadas de Observação da Terra:
  * cobertura do solo: ESA WorldCover 2021 (10 m, Sentinel-1/2) lida por janela de COG na AWS;
  * relevo: Copernicus DEM GLO-30 (COG na AWS) → declividade;
  * população: Kontur Population 2023 (hexágonos H3 r8, CC BY, derivado de GHSL/Facebook/Microsoft);
  * aeródromos: OurAirports (domínio público), com raio de 5 km medido em UTM (SIRGAS 2000 / UTM 23S).

Tudo é agregado em hexágonos H3 de resolução 7 (~5 km²), como nas aulas de GIS (H3, sjoin, buffer em UTM).
Saídas: GeoParquet (consultável com DuckDB) e indicadores por mês (probabilidade de cair em área urbana,
em água, perto de aeródromo e em terreno fácil de recuperar).

Índices (0–1, documentados e simples de auditar):
  exposição  = máx(fração urbana, população normalizada) ∨ 1 se a célula está a ≤ 5 km de um aeródromo
  risco      = P(pouso na célula) × exposição  (normalizado pelo máximo da área)
  recuperação = fração de terreno aberto (pastagem, agricultura, arbusto, solo exposto) × (1 − declividade/20°)
               × (1 − fração de água)
"""
from __future__ import annotations

import gzip
import json
import shutil
from pathlib import Path

import h3
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
SIG = RAIZ / "data" / "sig"
RES = RAIZ / "results" / "risco"
RES_H3 = 7
CAIXA = (-17.3, -14.2, -50.5, -45.5)  # lat_s, lat_n, lon_o, lon_l (contém >99,5% dos pousos simulados)
CA = "/root/.ccr/ca-bundle.crt"
WC_URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
DEM_URL = ("https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{ns}{la:02d}_00_{ew}{lo:03d}_00_DEM/"
           "Copernicus_DSM_COG_10_{ns}{la:02d}_00_{ew}{lo:03d}_00_DEM.tif")
KONTUR_URL = "https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/kontur_datasets/kontur_population_BR_20231101.gpkg.gz"
AEROPORTOS_URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"
CLASSES_WC = {10: "arvore", 20: "arbusto", 30: "campo", 40: "agricultura", 50: "urbano", 60: "solo_exposto",
              80: "agua", 90: "alagado", 95: "mangue", 100: "musgo"}
ABERTO = ["arbusto", "campo", "agricultura", "solo_exposto"]


def _env():
    import os

    import rasterio

    ca = CA if Path(CA).exists() else os.environ.get("SSL_CERT_FILE")
    return rasterio.Env(GDAL_CURL_CA_BUNDLE=ca, GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR") if ca else rasterio.Env()


def _celulas(lat, lon) -> np.ndarray:
    f = np.vectorize(lambda a, b: h3.latlng_to_cell(a, b, RES_H3), otypes=[object])
    return f(lat, lon)


def _ler_cog(url: str, fator: int, bbox):
    """Lê a janela bbox de um COG remoto já reamostrada (usa as overviews internas: sem baixar o arquivo todo)."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds

    lat_s, lat_n, lon_o, lon_l = bbox
    with rasterio.open("/vsicurl/" + url) as s:
        b = s.bounds
        jb = (max(lon_o, b.left), max(lat_s, b.bottom), min(lon_l, b.right), min(lat_n, b.top))
        if jb[0] >= jb[2] or jb[1] >= jb[3]:
            return None
        w = from_bounds(*jb, transform=s.transform)
        alt, larg = max(int(w.height // fator), 1), max(int(w.width // fator), 1)
        reamostra = Resampling.mode if s.dtypes[0] == "uint8" else Resampling.average
        a = s.read(1, window=w, out_shape=(alt, larg), resampling=reamostra)
        t = s.window_transform(w) * rasterio.Affine.scale(w.width / larg, w.height / alt)
    cols, rows = np.meshgrid(np.arange(larg) + 0.5, np.arange(alt) + 0.5)
    lon, lat = t * (cols, rows)
    return lat.ravel(), lon.ravel(), a.ravel(), abs(t.a)


# ----------------------------------------------------------------------------- camadas
def cobertura_solo() -> pd.DataFrame:
    """Fração de cada classe ESA WorldCover por hexágono (amostragem a ~150 m)."""
    lat_s, lat_n, lon_o, lon_l = CAIXA
    blocos = []
    with _env():
        for la in range(int(np.floor(lat_s / 3) * 3), int(np.ceil(lat_n / 3) * 3), 3):
            for lo in range(int(np.floor(lon_o / 3) * 3), int(np.ceil(lon_l / 3) * 3), 3):
                t = f"{'S' if la < 0 else 'N'}{abs(la):02d}{'W' if lo < 0 else 'E'}{abs(lo):03d}"
                r = _ler_cog(WC_URL.format(t=t), 16, CAIXA)
                if r is None:
                    continue
                lat, lon, cls, _ = r
                blocos.append(pd.DataFrame({"h3": _celulas(lat, lon), "classe": cls}))
                print("WorldCover", t, len(lat), flush=True)
    df = pd.concat(blocos, ignore_index=True)
    df = df[df["classe"] > 0]
    tab = pd.crosstab(df["h3"], df["classe"].map(CLASSES_WC), normalize="index")
    return tab.add_prefix("frac_")


def declividade() -> pd.DataFrame:
    """Declividade média (graus) por hexágono, a partir do Copernicus DEM GLO-30 (~240 m)."""
    lat_s, lat_n, lon_o, lon_l = CAIXA
    blocos = []
    with _env():
        for la in range(int(np.floor(lat_s)), int(np.ceil(lat_n))):
            for lo in range(int(np.floor(lon_o)), int(np.ceil(lon_l))):
                url = DEM_URL.format(ns="S" if la < 0 else "N", la=abs(la), ew="W" if lo < 0 else "E", lo=abs(lo))
                try:
                    r = _ler_cog(url, 8, CAIXA)
                except Exception as e:  # noqa: BLE001 - célula do DEM sem dado (oceano)
                    print("DEM ausente:", url.rsplit("/", 1)[-1], e)
                    continue
                if r is None:
                    continue
                lat, lon, z, passo = r
                # reconstrói a grade 2D para calcular o gradiente
                ny = len(np.unique(lat))
                nx = len(z) // ny
                zz = z.reshape(ny, nx).astype(float)
                lat2 = lat.reshape(ny, nx)
                dy = passo * 110_574.0
                dx = passo * 111_320.0 * np.cos(np.radians(lat2))
                gy, gx = np.gradient(zz)
                inc = np.degrees(np.arctan(np.hypot(gx / dx, gy / dy)))
                blocos.append(pd.DataFrame({"h3": _celulas(lat, lon), "declividade": inc.ravel(), "altitude": z}))
    df = pd.concat(blocos, ignore_index=True)
    return df.groupby("h3").agg(declividade_media=("declividade", "mean"), altitude_media=("altitude", "mean"))


def populacao() -> pd.DataFrame:
    """População (habitantes) por hexágono r7 somando os hexágonos r8 do Kontur."""
    import pyogrio

    gz = SIG / "kontur_population_BR_20231101.gpkg.gz"
    gpkg = SIG / "kontur_population_BR_20231101.gpkg"
    if not gpkg.exists():
        if not gz.exists():
            from .dados import _get

            SIG.mkdir(parents=True, exist_ok=True)
            gz.write_bytes(_get(KONTUR_URL).content)
        with gzip.open(gz, "rb") as fi, open(gpkg, "wb") as fo:
            shutil.copyfileobj(fi, fo)
    lat_s, lat_n, lon_o, lon_l = CAIXA
    from pyproj import Transformer

    tr = Transformer.from_crs(4326, 3857, always_xy=True)
    x0, y0 = tr.transform(lon_o, lat_s)
    x1, y1 = tr.transform(lon_l, lat_n)
    gdf = pyogrio.read_dataframe(gpkg, bbox=(x0, y0, x1, y1), columns=["h3", "population"], read_geometry=False)
    gdf["h3_7"] = [h3.cell_to_parent(c, RES_H3) for c in gdf["h3"]]
    return gdf.groupby("h3_7")[["population"]].sum().rename(columns={"population": "populacao"})


def aerodromos():
    import geopandas as gpd

    arq = SIG / "airports.csv"
    if not arq.exists():
        from .dados import _get

        SIG.mkdir(parents=True, exist_ok=True)
        arq.write_bytes(_get(AEROPORTOS_URL).content)
    a = pd.read_csv(arq, usecols=["ident", "type", "name", "latitude_deg", "longitude_deg", "iso_country"])
    lat_s, lat_n, lon_o, lon_l = CAIXA
    a = a[(a["iso_country"] == "BR") & a["type"].isin(["small_airport", "medium_airport", "large_airport"])
          & a["latitude_deg"].between(lat_s, lat_n) & a["longitude_deg"].between(lon_o, lon_l)]
    return gpd.GeoDataFrame(a, geometry=gpd.points_from_xy(a["longitude_deg"], a["latitude_deg"]), crs=4326)


# ----------------------------------------------------------------------------- integração
def grade_h3() -> gpd.GeoDataFrame:  # noqa: F821
    import geopandas as gpd
    from shapely.geometry import Polygon

    lat_s, lat_n, lon_o, lon_l = CAIXA
    poly = h3.LatLngPoly([(lat_s, lon_o), (lat_s, lon_l), (lat_n, lon_l), (lat_n, lon_o)])
    cells = sorted(h3.polygon_to_cells(poly, RES_H3))
    geoms = [Polygon([(lo, la) for la, lo in h3.cell_to_boundary(c)]) for c in cells]
    return gpd.GeoDataFrame({"h3": cells}, geometry=geoms, crs=4326).set_index("h3")


def construir_camadas() -> gpd.GeoDataFrame:  # noqa: F821
    RES.mkdir(parents=True, exist_ok=True)
    g = grade_h3()
    g = g.join(cobertura_solo()).join(declividade()).join(populacao())
    for c in [f"frac_{v}" for v in CLASSES_WC.values()]:
        if c not in g:
            g[c] = 0.0
    g = g.fillna({c: 0.0 for c in g.columns if c.startswith("frac_")} | {"populacao": 0.0})
    # aeródromos: buffer de 5 km em UTM 23S (SIRGAS 2000), depois volta para graus
    aer = aerodromos()
    buf = aer.to_crs(31983).buffer(5000).to_crs(4326)
    perto = g.geometry.intersects(buf.union_all())
    g["perto_aerodromo"] = perto.astype(float)
    area_km2 = g.to_crs(31983).area / 1e6
    g["dens_pop"] = g["populacao"] / area_km2
    g["exposicao"] = np.maximum(np.maximum(g["frac_urbano"], np.clip(g["dens_pop"] / 1000.0, 0, 1)), g["perto_aerodromo"])
    g["recuperacao"] = (g[[f"frac_{c}" for c in ABERTO]].sum(axis=1)
                        * np.clip(1 - g["declividade_media"].fillna(0) / 20.0, 0, 1) * (1 - g["frac_agua"]))
    aer[["ident", "type", "name", "latitude_deg", "longitude_deg"]].to_csv(RES / "aerodromos_area.csv", index=False)
    g.reset_index().to_parquet(RES / "camadas_h3.parquet")  # GeoParquet
    return g


def probabilidade_pouso(pousos: pd.DataFrame) -> pd.DataFrame:
    """P(pouso) por hexágono e mês a partir dos pontos simulados (colunas lat, lon, mes)."""
    p = pousos.assign(h3=_celulas(pousos["lat"].to_numpy(), pousos["lon"].to_numpy()))
    tab = pd.crosstab(p["h3"], p["mes"], normalize="columns")
    tab.columns = [f"p_{m:02d}" for m in tab.columns]
    tab["p_ano"] = p["h3"].value_counts(normalize=True)
    return tab


def rodar(arquivo_pousos: Path | None = None):
    import geopandas as gpd

    RES.mkdir(parents=True, exist_ok=True)
    cam = RES / "camadas_h3.parquet"
    g = gpd.read_parquet(cam).set_index("h3") if cam.exists() else construir_camadas()
    if arquivo_pousos is None:
        d = RAIZ / "results" / "climatologia"
        from .climatologia import SITIO_PADRAO as sp

        cands = sorted(d.glob(f"pousos_{sp}_*_*.parquet")) or sorted(d.glob(f"pousos_{sp}_*.parquet"))
        arquivo_pousos = cands[-1]
    pousos = pd.read_parquet(arquivo_pousos)
    prob = probabilidade_pouso(pousos)
    g = g.join(prob).fillna({c: 0.0 for c in prob.columns})
    g["risco"] = g["p_ano"] * g["exposicao"]
    g["risco"] = g["risco"] / g["risco"].max()
    g.reset_index().to_parquet(RES / "risco_h3.parquet")
    # indicadores mensais: probabilidade de o balão cair em cada tipo de área
    ind = {}
    for m in range(1, 13):
        c = f"p_{m:02d}"
        if c not in g:
            continue
        p = g[c]
        ind[m] = {
            "p_urbano_pct": round(float((p * g["frac_urbano"]).sum() * 100), 2),
            "p_agua_pct": round(float((p * g["frac_agua"]).sum() * 100), 2),
            "p_ate5km_aerodromo_pct": round(float((p * g["perto_aerodromo"]).sum() * 100), 1),
            "p_area_habitada_pct": round(float((p * (g["dens_pop"] > 100)).sum() * 100), 1),
            "recuperacao_media": round(float((p * g["recuperacao"]).sum()), 3),
        }
    tot = g["p_ano"]
    resumo = {
        "celulas_h3": len(g), "resolucao_h3": RES_H3,
        "fontes": {"cobertura": "ESA WorldCover 2021 v200", "relevo": "Copernicus DEM GLO-30",
                   "populacao": "Kontur Population 2023-11-01", "aerodromos": "OurAirports"},
        "ano": {"p_urbano_pct": round(float((tot * g["frac_urbano"]).sum() * 100), 2),
                "p_agua_pct": round(float((tot * g["frac_agua"]).sum() * 100), 2),
                "p_ate5km_aerodromo_pct": round(float((tot * g["perto_aerodromo"]).sum() * 100), 1),
                "p_area_habitada_pct": round(float((tot * (g["dens_pop"] > 100)).sum() * 100), 1),
                "recuperacao_media": round(float((tot * g["recuperacao"]).sum()), 3)},
        "por_mes": ind,
        "arquivo_pousos": arquivo_pousos.name, "n_pousos": len(pousos),
    }
    # melhor janela: menor risco ponderado e maior recuperação
    score = {m: v["recuperacao_media"] - v["p_area_habitada_pct"] / 100 - v["p_ate5km_aerodromo_pct"] / 100 for m, v in ind.items()}
    resumo["meses_recomendados"] = [int(m) for m in sorted(score, key=score.get, reverse=True)[:3]]
    (RES / "indicadores.json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False))
    return g, resumo


def indicadores_pousos(lat, lon) -> dict | None:
    """Para uma nuvem de pousos (ex.: a previsão de amanhã): chance de área urbana, água, aeródromo e recuperação."""
    cam = RES / "camadas_h3.parquet"
    if not cam.exists():
        return None
    g = pd.read_parquet(cam, columns=["h3", "frac_urbano", "frac_agua", "perto_aerodromo", "recuperacao", "dens_pop"]).set_index("h3")
    c = pd.Series(_celulas(np.asarray(lat), np.asarray(lon)))
    fora = ~c.isin(g.index)
    x = g.reindex(c).fillna(0.0)
    return {"p_urbano_pct": round(float(x["frac_urbano"].mean() * 100), 1),
            "p_agua_pct": round(float(x["frac_agua"].mean() * 100), 1),
            "p_ate5km_aerodromo_pct": round(float(x["perto_aerodromo"].mean() * 100), 1),
            "p_area_habitada_pct": round(float((x["dens_pop"] > 100).mean() * 100), 1),
            "recuperacao_media": round(float(x["recuperacao"].mean()), 2),
            "pct_fora_da_area_mapeada": round(float(fora.mean() * 100), 1)}


def consulta_duckdb():
    """Exemplo de consulta OLAP (aula de DuckDB): as 10 células de maior risco, direto do GeoParquet."""
    import duckdb

    arq = (RES / "risco_h3.parquet").as_posix()
    return duckdb.sql(f"""
        SELECT h3, round(p_ano*100, 2) AS p_pouso_pct, round(frac_urbano, 2) AS urbano,
               round(populacao) AS hab, perto_aerodromo, round(risco, 3) AS risco
        FROM '{arq}' ORDER BY risco DESC LIMIT 10""").df()


if __name__ == "__main__":
    import sys

    if "camadas" in sys.argv:
        construir_camadas()
    g, r = rodar()
    print(json.dumps(r, indent=1, ensure_ascii=False))
    print(consulta_duckdb().to_string())
