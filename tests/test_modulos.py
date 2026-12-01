"""Testes dos módulos de validação, ML, risco e previsão (não precisam de dados baixados)."""
import numpy as np
import pandas as pd

from strato_bsb.fisica import CampoVento, simular
from strato_bsb.ml import AnoAFrente, _deriva_subida
from strato_bsb.previsao import ruido_vento
from strato_bsb.validacao_brasil import _cobertura, _regiao


def test_validacao_cruzada_nunca_usa_o_futuro():
    anos = np.array([2015] * 3 + [2016] * 3 + [2017] * 3 + [2018] * 3)
    cv = AnoAFrente([2017, 2018])
    dobras = list(cv.split(np.zeros(len(anos)), groups=anos))
    assert len(dobras) == 2
    for tr, va in dobras:
        assert anos[tr].max() < anos[va].min()


def test_deriva_subida_com_vento_constante():
    z = np.linspace(1000, 26000, 60)
    b = pd.DataFrame({"lancamento": "t", "z_m": z, "u": 10.0, "v": 0.0})
    d = _deriva_subida(b, "u", "v")
    # 25 km de subida a 5 m/s = 5000 s; com 10 m/s de vento = 50 km para leste
    assert abs(d["dx_km"].iloc[0] - 50.0) < 1e-6
    assert abs(d["dy_km"].iloc[0]) < 1e-9


def test_regiao_por_sitio():
    assert _regiao(-15.86, -47.9, "83378") == "Centro-Oeste"
    assert _regiao(-27.67, -48.54, "83899") == "Sul"
    assert _regiao(-34.6, -58.5, None) == "Exterior"


def test_cobertura_monte_carlo():
    rng = np.random.default_rng(0)
    lats = rng.normal(-15.0, 0.1, 5000)
    lons = rng.normal(-48.0, 0.1, 5000)
    assert _cobertura(lats, lons, -15.0, -48.0, -15.0) < 0.05     # no centro: confiança ~0
    assert _cobertura(lats, lons, -15.0, -47.0, -15.0) > 0.99     # 10 desvios: fora de tudo


def test_ruido_cresce_com_antecedencia():
    assert ruido_vento(24) <= ruido_vento(72) <= ruido_vento(120)


def test_ruido_de_vento_espalha_os_pousos():
    lat = np.array([-16.0, -15.0])
    lon = np.array([-49.0, -47.0])
    z = np.array([0.0, 40000.0])
    campo = CampoVento(lat, lon, z, np.full((2, 2, 2), 5.0), np.zeros((2, 2, 2)))
    n = 200
    r0 = simular(campo, np.full(n, -15.5), -48.0, 1000.0, 5.0, 25000.0, 5.5, h_solo=1000.0)
    r1 = simular(campo, np.full(n, -15.5), -48.0, 1000.0, 5.0, 25000.0, 5.5, h_solo=1000.0, ruido_vento=2.0,
                 rng=np.random.default_rng(1))
    assert np.std(r0["lon"]) < 1e-9
    assert np.std(r1["lon"]) > 0.01
