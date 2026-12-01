import numpy as np

from strato_bsb.fisica import CampoVento, isa_altitude, isa_densidade, isa_temp_pressao, simular, uv_de_vel_dir, vento_vel_dir


def campo_constante(u0, v0):
    lat = np.arange(-20, -10.9, 0.25)
    lon = np.arange(-53, -42.9, 0.25)
    z = np.linspace(0, 40000, 30)
    shp = (len(z), len(lat), len(lon))
    return CampoVento(lat, lon, z, np.full(shp, u0), np.full(shp, v0))


def test_isa():
    t, p = isa_temp_pressao(0.0)
    assert abs(p - 101325) < 1 and abs(t - 288.15) < 1e-6
    assert abs(isa_densidade(0.0) - 1.225) < 1e-3
    for h in (1000.0, 11000.0, 25000.0, 35000.0):
        _, p = isa_temp_pressao(h)
        assert abs(isa_altitude(p / 100) - h) < 1.0


def test_conversao_vento():
    vel, d = vento_vel_dir(0.0, -10.0)  # soprando para o sul = vento de norte
    assert abs(vel - 10) < 1e-9 and abs(d - 0.0) < 1e-9
    vel, d = vento_vel_dir(10.0, 0.0)  # soprando para leste = vento de oeste
    assert abs(d - 270.0) < 1e-9
    u, v = uv_de_vel_dir(10.0, 270.0)
    assert abs(u - 10) < 1e-9 and abs(v) < 1e-9


def test_vento_nulo_pousa_no_lancamento():
    r = simular(campo_constante(0, 0), -15.9, -48.0, 1100.0, 5.0, 30000.0, 5.0)
    assert abs(r["lat"][0] + 15.9) < 1e-9 and abs(r["lon"][0] + 48.0) < 1e-9


def test_vento_constante_deslocamento():
    r = simular(campo_constante(10.0, 0.0), -15.9, -48.0, 1100.0, 5.0, 30000.0, 5.0, dt=5.0)
    from pyproj import Geod
    _, _, dist = Geod(ellps="WGS84").inv(-48.0, -15.9, r["lon"][0], r["lat"][0])
    assert abs(dist - 10.0 * r["duracao_s"][0]) / dist < 0.01


def test_convergencia_dt():
    rng = np.random.default_rng(1)
    c = campo_constante(0, 0)
    c.u = rng.normal(0, 10, c.u.shape)
    a = simular(c, -15.9, -48.0, 1100.0, 5.0, 30000.0, 5.0, dt=10.0)
    b = simular(c, -15.9, -48.0, 1100.0, 5.0, 30000.0, 5.0, dt=5.0)
    assert abs(a["lon"][0] - b["lon"][0]) < 0.01
