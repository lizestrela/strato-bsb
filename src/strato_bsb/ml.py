"""Aprendizado de máquina: correção estatística do vento do modelo com radiossondagens reais (MOS).

Problema: o simulador físico usa o vento de um modelo (ERA5 na climatologia; GFS na previsão).
O vento do modelo tem erros sistemáticos (viés por camada, estação do ano, cisalhamento) e aleatórios.
As ~9 mil radiossondagens oficiais de Brasília (IGRA, estação 83378) medem o vento real a cada lançamento.

Tarefa supervisionada (regressão): prever o resíduo r = vento_observado − vento_modelo (componentes u e v)
a partir do próprio perfil do modelo + nível + época do ano. O vento corrigido é vento_modelo + r̂.

Protocolo (aulas 15 e 17 do curso):
  * divisão TEMPORAL: treino 2015–2024, teste 2025–2026 (nenhuma informação do futuro no treino);
  * validação cruzada temporal "forward chaining" por ano dentro do treino para escolher hiperparâmetros;
  * re-treino com todo o treino e UMA avaliação no teste;
  * baselines: (0) modelo cru, sem correção; (1) viés médio por camada (correção climatológica simples);
  * modelos: Ridge (linear), Random Forest, Gradient Boosting (HistGradientBoosting) e MLP;
  * métricas: RMSE vetorial (m/s), MAE por componente, R² do resíduo e, o que importa no fim,
    o erro da DERIVA do balão na subida (km) obtida integrando o vento corrigido;
  * incerteza: Gradient Boosting quantílico (10% e 90%) e a cobertura real do intervalo de 80% no teste.

Atenção (limitação honesta): o ERA5 assimila essas mesmas sondagens, então o resíduo ERA5 × sonda é menor
que o de uma previsão real. Por isso o mesmo procedimento também é aplicado ao GFS de 48 h quando disponível.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results" / "ml"
EST_LAT, EST_LON = -15.8729, -47.9241  # radiossonda de Brasília (IGRA BRM00083378)
ANO_TESTE = 2025
SUBIDA_REF = 5.0  # m/s, taxa de subida usada para converter vento em deriva (mediana das sondas do DF)

FEATURES = ["lnp", "u_m", "v_m", "vel_m", "dudlnp", "dvdlnp", "u_acima", "v_acima", "u_abaixo", "v_abaixo",
            "mes_sin", "mes_cos"]


# ----------------------------------------------------------------------------- montagem da base
def _perfil_modelo_era5(t: dt.datetime):
    p = RAIZ / "data" / "era5" / f"era5_{t:%Y%m%d%H}.npz"
    if not p.exists():
        return None
    lat = np.load(RAIZ / "data" / "era5" / "lat.npy")
    lon = np.load(RAIZ / "data" / "era5" / "lon.npy")
    niv = np.load(RAIZ / "data" / "era5" / "niveis_hpa.npy").astype(float)
    d = np.load(p)
    return niv, _bilinear(d["u"], lat, lon), _bilinear(d["v"], lat, lon)


def _perfil_modelo_gfs(t: dt.datetime, lead: int = 48):
    c = t - dt.timedelta(hours=lead)
    p = RAIZ / "data" / "gfs_mos" / f"gfs_{c:%Y%m%d%H}_f{lead:03d}.npz"
    if not p.exists():
        return None
    d = np.load(p)
    return d["nivel_hpa"].astype(float), _bilinear(d["u"], d["lat"], d["lon"]), _bilinear(d["v"], d["lat"], d["lon"])


def _bilinear(c, lat, lon):
    lat = np.asarray(lat, float)
    lon = np.asarray(lon, float)
    if lat[0] > lat[-1]:
        lat, c = lat[::-1], c[:, ::-1]
    iy = int(np.searchsorted(lat, EST_LAT)) - 1
    ix = int(np.searchsorted(lon, EST_LON)) - 1
    fy = (EST_LAT - lat[iy]) / (lat[iy + 1] - lat[iy])
    fx = (EST_LON - lon[ix]) / (lon[ix + 1] - lon[ix])
    return (c[:, iy, ix] * (1 - fy) * (1 - fx) + c[:, iy + 1, ix] * fy * (1 - fx)
            + c[:, iy, ix + 1] * (1 - fy) * fx + c[:, iy + 1, ix + 1] * fy * fx).astype(float)


def montar_base(fonte: str = "era5") -> pd.DataFrame:
    """Une cada nível de vento observado (IGRA) ao vento do modelo no mesmo horário e pressão."""
    pf = pd.read_parquet(RAIZ / "data" / "processado" / "igra_perfis.parquet")
    pf = pf[(pf["p_hpa"] <= 900) & (pf["p_hpa"] >= 10)]
    perfil = _perfil_modelo_era5 if fonte == "era5" else _perfil_modelo_gfs
    blocos = []
    for t, g in pf.groupby("lancamento"):
        t = t.to_pydatetime()
        if t.hour not in (0, 12) or t.year < 2015:
            continue
        m = perfil(t)
        if m is None:
            continue
        niv, um, vm = m
        o = np.argsort(niv)
        lnn, um, vm = np.log(niv[o]), um[o], vm[o]  # crescente em ln p
        lnp = np.log(g["p_hpa"].to_numpy())

        def em(x, lp, eixo=lnn):
            return np.interp(lp, eixo, x)

        du_dl = np.gradient(um, lnn)
        dv_dl = np.gradient(vm, lnn)
        blocos.append(pd.DataFrame({
            "lancamento": t, "ano": t.year, "p_hpa": g["p_hpa"].to_numpy(), "z_m": g["z_m"].to_numpy(), "lnp": lnp,
            "u_obs": g["u"].to_numpy(), "v_obs": g["v"].to_numpy(),
            "u_m": em(um, lnp), "v_m": em(vm, lnp),
            "dudlnp": em(du_dl, lnp), "dvdlnp": em(dv_dl, lnp),
            "u_acima": em(um, lnp - 0.25), "v_acima": em(vm, lnp - 0.25),
            "u_abaixo": em(um, lnp + 0.25), "v_abaixo": em(vm, lnp + 0.25),
            "mes_sin": np.sin(2 * np.pi * t.month / 12), "mes_cos": np.cos(2 * np.pi * t.month / 12),
            "hora12": float(t.hour == 12),
        }))
    b = pd.concat(blocos, ignore_index=True)
    b["vel_m"] = np.hypot(b["u_m"], b["v_m"])
    b["ru"] = b["u_obs"] - b["u_m"]
    b["rv"] = b["v_obs"] - b["v_m"]
    # controle de qualidade: descarta resíduos absurdos (erro de decodificação da mensagem TEMP)
    b = b[(b["ru"].abs() < 30) & (b["rv"].abs() < 30)].reset_index(drop=True)
    return b


# ----------------------------------------------------------------------------- validação temporal
class AnoAFrente:
    """Validação cruzada temporal: treina com os anos < A e valida no ano A, para os últimos k anos do treino."""

    def __init__(self, anos_validacao):
        self.anos = list(anos_validacao)

    def split(self, X, y=None, groups=None):
        g = np.asarray(groups)
        for a in self.anos:
            tr, va = np.nonzero(g < a)[0], np.nonzero(g == a)[0]
            if len(tr) and len(va):
                yield tr, va

    def get_n_splits(self, X=None, y=None, groups=None):
        return len(self.anos)


def _modelos():
    return {
        "Ridge": (make_pipeline(StandardScaler(), Ridge()), {"ridge__alpha": [0.1, 10.0, 1000.0]}),
        "RandomForest": (RandomForestRegressor(n_estimators=150, n_jobs=-1, random_state=0),
                         {"max_depth": [8, 14], "min_samples_leaf": [20, 80]}),
        "GradientBoosting": (HistGradientBoostingRegressor(random_state=0),
                             {"learning_rate": [0.05, 0.1], "max_depth": [4, 8], "max_iter": [300]}),
        "MLP": (make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(64, 32), early_stopping=True,
                                                             max_iter=200, random_state=0)),
                {"mlpregressor__alpha": [1e-4, 1e-2], "mlpregressor__learning_rate_init": [1e-3]}),
    }


def _deriva_subida(b: pd.DataFrame, u_col: str, v_col: str) -> pd.DataFrame:
    """Deriva horizontal na subida (km) integrando o vento em z com taxa de subida constante."""
    out = []
    for t, g in b.groupby("lancamento"):
        g = g.sort_values("z_m")
        z = g["z_m"].to_numpy()
        if len(z) < 10 or z.max() < 15000:
            continue
        dz = np.diff(z)
        um = 0.5 * (g[u_col].to_numpy()[1:] + g[u_col].to_numpy()[:-1])
        vm = 0.5 * (g[v_col].to_numpy()[1:] + g[v_col].to_numpy()[:-1])
        out.append((t, (um * dz).sum() / SUBIDA_REF / 1000, (vm * dz).sum() / SUBIDA_REF / 1000))
    return pd.DataFrame(out, columns=["lancamento", "dx_km", "dy_km"]).set_index("lancamento")


def avaliar(fonte: str = "era5", n_cv_max: int = 60_000) -> dict:
    out_dir = RES / fonte
    out_dir.mkdir(parents=True, exist_ok=True)
    b = montar_base(fonte)
    b.to_parquet(out_dir / "base.parquet")
    # ERA5 (2015–2026): treino até 2024, teste 2025–2026, CV por ano.
    # GFS 48 h (só 2025–2026 no arquivo baixado): treino 2025, teste 2026, CV por trimestre de 2025.
    ano_teste = ANO_TESTE if fonte == "era5" else 2026
    b["bloco"] = b["ano"] if fonte == "era5" else b["ano"] * 10 + (pd.to_datetime(b["lancamento"]).dt.month - 1) // 3 + 1
    tr, te = b[b["ano"] < ano_teste], b[b["ano"] >= ano_teste].copy()
    anos_tr = sorted(tr["bloco"].unique())
    cv = AnoAFrente(anos_tr[-4:] if fonte == "era5" else anos_tr[-3:])
    rng = np.random.default_rng(0)
    sub = tr.iloc[rng.permutation(len(tr))[: n_cv_max]] if len(tr) > n_cv_max else tr

    resultados = {"fonte": fonte, "n_treino": len(tr), "n_teste": len(te),
                  "sondagens_treino": int(tr["lancamento"].nunique()), "sondagens_teste": int(te["lancamento"].nunique()),
                  "blocos_treino": [int(anos_tr[0]), int(anos_tr[-1])], "blocos_validacao_cv": [int(a) for a in cv.anos],
                  "ano_inicio_teste": int(ano_teste),
                  "features": FEATURES, "modelos": {}, "hiperparametros": {}}

    def metricas(ru_hat, rv_hat, nome):
        eu = te["u_obs"] - (te["u_m"] + ru_hat)
        ev = te["v_obs"] - (te["v_m"] + rv_hat)
        r2u = 1 - (eu**2).sum() / ((te["ru"] - te["ru"].mean()) ** 2).sum()
        r2v = 1 - (ev**2).sum() / ((te["rv"] - te["rv"].mean()) ** 2).sum()
        te[f"u_{nome}"] = te["u_m"] + ru_hat
        te[f"v_{nome}"] = te["v_m"] + rv_hat
        return {"rmse_vetorial_ms": round(float(np.sqrt((eu**2 + ev**2).mean())), 3),
                "mae_u_ms": round(float(eu.abs().mean()), 3), "mae_v_ms": round(float(ev.abs().mean()), 3),
                "r2_residuo_u": round(float(r2u), 3), "r2_residuo_v": round(float(r2v), 3)}

    # baseline 0: modelo cru
    resultados["modelos"]["Sem correção"] = metricas(0.0, 0.0, "cru")
    # baseline 1: viés médio por faixa de pressão (aprendido só no treino)
    faixas = pd.cut(b["lnp"], bins=np.linspace(np.log(10), np.log(900), 25))  # 24 faixas de pressão
    vies = b.loc[tr.index].groupby(faixas.loc[tr.index], observed=False)[["ru", "rv"]].mean()
    ft = faixas.loc[te.index]
    resultados["modelos"]["Viés por camada"] = metricas(vies["ru"].reindex(ft).to_numpy(), vies["rv"].reindex(ft).to_numpy(), "vies")

    melhores = {}
    for nome, (est, grade) in _modelos().items():
        t0 = time.time()
        preds = {}
        hp = {}
        for alvo in ("ru", "rv"):
            gs = GridSearchCV(est, grade, cv=cv, scoring="neg_root_mean_squared_error", n_jobs=1 if nome == "RandomForest" else -1)
            gs.fit(sub[FEATURES], sub[alvo], groups=sub["bloco"])
            final = gs.best_estimator_.fit(tr[FEATURES], tr[alvo])  # re-treino com todo o treino
            preds[alvo] = final.predict(te[FEATURES])
            hp[alvo] = {"melhores": {k: (v if not isinstance(v, np.generic) else v.item()) for k, v in gs.best_params_.items()},
                        "rmse_cv_ms": round(float(-gs.best_score_), 3)}
            melhores[(nome, alvo)] = final
        resultados["modelos"][nome] = metricas(preds["ru"], preds["rv"], nome) | {"tempo_s": round(time.time() - t0, 1)}
        resultados["hiperparametros"][nome] = {"grade": {k: [x for x in v] for k, v in grade.items()}, **hp}
        print(nome, resultados["modelos"][nome], flush=True)

    # escolhe pelo RMSE da validação cruzada (não pelo teste!)
    cv_rmse = {n: np.mean([resultados["hiperparametros"][n][a]["rmse_cv_ms"] for a in ("ru", "rv")]) for n in _modelos()}
    escolhido = min(cv_rmse, key=cv_rmse.get)
    resultados["modelo_escolhido_pela_cv"] = escolhido
    for alvo in ("ru", "rv"):
        joblib.dump(melhores[(escolhido, alvo)], out_dir / f"modelo_{alvo}.joblib", compress=3)

    # incerteza: gradient boosting quantílico (intervalo de 80%)
    cob = {}
    for alvo, comp in (("ru", "u"), ("rv", "v")):
        q = {}
        for a in (0.1, 0.9):
            m = HistGradientBoostingRegressor(loss="quantile", quantile=a, learning_rate=0.1, max_depth=6, max_iter=300, random_state=0)
            q[a] = m.fit(tr[FEATURES], tr[alvo]).predict(te[FEATURES])
        dentro = (te[alvo] >= q[0.1]) & (te[alvo] <= q[0.9])
        cob[comp] = {"cobertura_intervalo_80": round(float(dentro.mean()), 3),
                     "largura_media_ms": round(float(np.mean(q[0.9] - q[0.1])), 2)}
        te[f"{alvo}_q10"], te[f"{alvo}_q90"] = q[0.1], q[0.9]
    resultados["incerteza_quantilica"] = cob

    # importância das variáveis (permutação no teste, modelo escolhido, componente u)
    from sklearn.inspection import permutation_importance

    amostra = te.sample(min(20000, len(te)), random_state=0)
    pi = permutation_importance(melhores[(escolhido, "ru")], amostra[FEATURES], amostra["ru"], n_repeats=5, random_state=0,
                                scoring="neg_root_mean_squared_error")
    resultados["importancia_permutacao_u"] = {f: round(float(v), 3) for f, v in
                                              sorted(zip(FEATURES, pi.importances_mean), key=lambda x: -x[1])}

    # erro por camada (teste)
    te["faixa_km"] = (te["z_m"] // 3000 * 3).astype(int)
    por_cam = {}
    for k, g in te.groupby("faixa_km"):
        if len(g) < 200:
            continue
        linha = {"n": len(g)}
        for n in ("cru", "vies", escolhido):
            linha[n] = round(float(np.sqrt(((g["u_obs"] - g[f"u_{n}"]) ** 2 + (g["v_obs"] - g[f"v_{n}"]) ** 2).mean())), 2)
        por_cam[f"{k}-{k + 3} km"] = linha
    resultados["rmse_por_camada_teste"] = por_cam

    # impacto na trajetória: deriva na subida com vento observado × modelo cru × corrigido
    ref = _deriva_subida(te, "u_obs", "v_obs")
    traj = {}
    for n in ("cru", "vies", escolhido):
        d = _deriva_subida(te, f"u_{n}", f"v_{n}").reindex(ref.index)
        e = np.hypot(d["dx_km"] - ref["dx_km"], d["dy_km"] - ref["dy_km"])
        traj[n] = {"mediana_km": round(float(e.median()), 2), "media_km": round(float(e.mean()), 2),
                   "p90_km": round(float(np.percentile(e.dropna(), 90)), 2)}
    traj["deriva_subida_obs_mediana_km"] = round(float(np.hypot(ref["dx_km"], ref["dy_km"]).median()), 1)
    traj["sondagens"] = len(ref)
    resultados["erro_deriva_subida_teste"] = traj
    te.to_parquet(out_dir / "teste_predicoes.parquet")
    (out_dir / "metricas.json").write_text(json.dumps(resultados, indent=2, ensure_ascii=False))
    return resultados


if __name__ == "__main__":
    import sys

    r = avaliar(sys.argv[1] if len(sys.argv) > 1 else "era5")
    print(json.dumps(r, indent=1, ensure_ascii=False))
