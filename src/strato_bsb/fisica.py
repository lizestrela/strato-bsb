"""Física do voo: atmosfera padrão, campo de vento e simulador de trajetória (RK4, vetorizado)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

R_TERRA = 6_371_000.0
G0 = 9.80665
RD = 287.05287
RHO0 = 1.225  # densidade ao nível do mar (ISA)

# Camadas da atmosfera padrão (ISA / US 1976): base (m), T base (K), gradiente (K/m), p base (Pa)
_CAMADAS = [
    (0.0, 288.15, -0.0065, 101325.0),
    (11000.0, 216.65, 0.0, 22632.06),
    (20000.0, 216.65, 0.001, 5474.889),
    (32000.0, 228.65, 0.0028, 868.0187),
    (47000.0, 270.65, 0.0, 110.9063),
]


def _camada(h):
    h = np.asarray(h, dtype=float)
    k = np.zeros(h.shape, dtype=int)
    for i, (hb, *_r) in enumerate(_CAMADAS):
        k = np.where(h >= hb, i, k)
    return k


def isa_temp_pressao(h):
    """Temperatura (K) e pressão (Pa) da atmosfera padrão na altitude h (m)."""
    h = np.asarray(h, dtype=float)
    k = _camada(h)
    hb = np.array([c[0] for c in _CAMADAS])[k]
    tb = np.array([c[1] for c in _CAMADAS])[k]
    lb = np.array([c[2] for c in _CAMADAS])[k]
    pb = np.array([c[3] for c in _CAMADAS])[k]
    t = tb + lb * (h - hb)
    with np.errstate(divide="ignore", invalid="ignore"):
        p_grad = pb * (tb / t) ** (G0 / (RD * lb))
    p_iso = pb * np.exp(-G0 * (h - hb) / (RD * tb))
    p = np.where(lb == 0.0, p_iso, p_grad)
    return t, p


def isa_densidade(h):
    t, p = isa_temp_pressao(h)
    return p / (RD * t)


def isa_altitude(p_hpa):
    """Altitude (m) da atmosfera padrão correspondente à pressão p (hPa)."""
    p = np.asarray(p_hpa, dtype=float) * 100.0
    h = np.zeros(p.shape)
    for hb, tb, lb, pb in _CAMADAS:
        if lb == 0.0:
            hc = hb - RD * tb / G0 * np.log(p / pb)
        else:
            hc = hb + tb / lb * ((p / pb) ** (-RD * lb / G0) - 1.0)
        h = np.where(p <= pb, hc, h)
    return h


def vento_vel_dir(u, v):
    """Velocidade (m/s) e direção meteorológica (de onde o vento vem, graus) a partir de u (leste) e v (norte)."""
    u = np.asarray(u, dtype=float)
    v = np.asarray(v, dtype=float)
    vel = np.hypot(u, v)
    direcao = (270.0 - np.degrees(np.arctan2(v, u))) % 360.0
    return vel, direcao


def uv_de_vel_dir(vel, direcao):
    rad = np.radians(direcao)
    return -vel * np.sin(rad), -vel * np.cos(rad)


@dataclass
class CampoVento:
    """Vento em níveis de pressão numa grade regular lat/lon.

    lat: (ny,) em qualquer ordem; lon: (nx,) crescente; z: altura (m) de cada nível,
    (nz,) ou (nz, ny, nx); u, v: (nz, ny, nx) em m/s.
    """

    lat: np.ndarray
    lon: np.ndarray
    z: np.ndarray
    u: np.ndarray
    v: np.ndarray

    def __post_init__(self):
        if self.lat[0] > self.lat[-1]:  # deixa a latitude crescente
            self.lat = self.lat[::-1]
            self.u = self.u[:, ::-1]
            self.v = self.v[:, ::-1]
            if self.z.ndim == 3:
                self.z = self.z[:, ::-1]
        ordem = np.argsort(self.z if self.z.ndim == 1 else self.z.mean(axis=(1, 2)))
        self.u, self.v = self.u[ordem], self.v[ordem]
        self.z = self.z[ordem]

    def truncado(self, z_max: float) -> CampoVento:
        """Cópia em que o vento acima de z_max repete o do último nível abaixo dele."""
        zc = self.z if self.z.ndim == 1 else self.z.mean(axis=(1, 2))
        k = int(np.searchsorted(zc, z_max)) - 1
        u, v = self.u.copy(), self.v.copy()
        u[k + 1:] = u[k]
        v[k + 1:] = v[k]
        return CampoVento(self.lat.copy(), self.lon.copy(), self.z.copy(), u, v)

    def amostrar(self, lat, lon, h):
        lat = np.clip(np.asarray(lat, float), self.lat[0], self.lat[-1])
        lon = np.clip(np.asarray(lon, float), self.lon[0], self.lon[-1])
        h = np.asarray(h, float)
        iy = np.clip(np.searchsorted(self.lat, lat) - 1, 0, len(self.lat) - 2)
        ix = np.clip(np.searchsorted(self.lon, lon) - 1, 0, len(self.lon) - 2)
        fy = (lat - self.lat[iy]) / (self.lat[iy + 1] - self.lat[iy])
        fx = (lon - self.lon[ix]) / (self.lon[ix + 1] - self.lon[ix])

        def bil(c):  # c: (nz, ny, nx) -> (N, nz)
            a = c[:, iy, ix] * (1 - fy) * (1 - fx) + c[:, iy + 1, ix] * fy * (1 - fx)
            b = c[:, iy, ix + 1] * (1 - fy) * fx + c[:, iy + 1, ix + 1] * fy * fx
            return (a + b).T

        uc, vc = bil(self.u), bil(self.v)
        zc = bil(self.z) if self.z.ndim == 3 else np.broadcast_to(self.z, uc.shape)
        k = np.clip((zc <= h[:, None]).sum(axis=1) - 1, 0, zc.shape[1] - 2)
        n = np.arange(len(h))
        z0, z1 = zc[n, k], zc[n, k + 1]
        f = np.clip((h - z0) / np.maximum(z1 - z0, 1e-6), 0.0, 1.0)
        return uc[n, k] * (1 - f) + uc[n, k + 1] * f, vc[n, k] * (1 - f) + vc[n, k + 1] * f


def simular(campo: CampoVento, lat0, lon0, h0, subida, estouro, w0, h_solo=None, dt=10.0,
            ruido_vento=None, rng=None, guardar_trilha=False):
    """Integra N trajetórias (arrays de mesmo tamanho) até o pouso. Retorna dict com pouso e duração.

    subida: taxa de subida (m/s); estouro: altitude de estouro (m); w0: velocidade de descida ao nível do mar (m/s).
    ruido_vento: desvio-padrão (m/s) de uma perturbação constante por trajetória em u e v (Monte Carlo).
    """
    lat = np.atleast_1d(np.asarray(lat0, float)).copy()
    n = lat.size
    lon = np.broadcast_to(np.asarray(lon0, float), (n,)).copy()
    h = np.broadcast_to(np.asarray(h0, float), (n,)).copy()
    subida = np.broadcast_to(np.asarray(subida, float), (n,))
    estouro = np.broadcast_to(np.asarray(estouro, float), (n,))
    w0 = np.broadcast_to(np.asarray(w0, float), (n,))
    h_solo = h.copy() if h_solo is None else np.broadcast_to(np.asarray(h_solo, float), (n,))
    rng = rng or np.random.default_rng(0)
    du = np.zeros(n)
    dv = np.zeros(n)
    if ruido_vento is not None:
        du = rng.normal(0, ruido_vento, n)
        dv = rng.normal(0, ruido_vento, n)
    subindo = np.ones(n, bool)
    ativo = np.ones(n, bool)
    t = np.zeros(n)
    trilha = [] if guardar_trilha else None

    def vel_vertical(hh, sub):
        desc = -w0_a * np.sqrt(RHO0 / isa_densidade(np.maximum(hh, 0.0)))
        return np.where(sub, subida_a, desc)

    def derivadas(la, lo, hh, sub):
        u, v = campo.amostrar(la, lo, hh)
        u = u + du_a
        v = v + dv_a
        r = R_TERRA + hh
        return (np.degrees(v / r), np.degrees(u / (r * np.cos(np.radians(la)))), vel_vertical(hh, sub))

    for _ in range(40000):
        if not ativo.any():
            break
        a = ativo.copy()
        la, lo, hh, sub = lat[a], lon[a], h[a], subindo[a]
        du_a, dv_a, w0_a, subida_a = du[a], dv[a], w0[a], subida[a]
        k1 = derivadas(la, lo, hh, sub)
        k2 = derivadas(la + 0.5 * dt * k1[0], lo + 0.5 * dt * k1[1], hh + 0.5 * dt * k1[2], sub)
        k3 = derivadas(la + 0.5 * dt * k2[0], lo + 0.5 * dt * k2[1], hh + 0.5 * dt * k2[2], sub)
        k4 = derivadas(la + dt * k3[0], lo + dt * k3[1], hh + dt * k3[2], sub)
        lat[a] = la + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        lon[a] = lo + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        h[a] = hh + dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])
        t[a] += dt
        passou = subindo & (h >= estouro)
        h[passou] = estouro[passou]
        subindo[passou] = False
        pousou = (~subindo) & (h <= h_solo) & ativo
        h[pousou] = h_solo[pousou]
        ativo &= ~pousou
        if guardar_trilha:
            trilha.append(np.stack([lat.copy(), lon.copy(), h.copy()], axis=1))
    out = {"lat": lat, "lon": lon, "duracao_s": t}
    if guardar_trilha:
        out["trilha"] = np.stack(trilha, axis=1)  # (N, passos, 3)
    return out
