"""Roda o projeto inteiro, na ordem, com cache: o que já foi baixado/calculado não é refeito.

uv run python -m strato_bsb.pipeline            # tudo
uv run python -m strato_bsb.pipeline figuras    # só figuras + site (usa os resultados existentes)

Tempo aproximado do zero numa máquina de 2 núcleos: ~3 h (a maior parte é o download do ERA5 2015–2026).
"""
from __future__ import annotations

import datetime as dt
import sys
import time


def etapa(nome, f, *a, **k):
    t0 = time.time()
    print(f"\n=== {nome} ===", flush=True)
    r = f(*a, **k)
    print(f"--- {nome}: {time.time() - t0:.0f} s", flush=True)
    return r


def tudo():
    from . import climatologia, dados, igra, ml, risco, validacao, validacao_brasil, ventos, voos

    # 1. dados
    etapa("SondeHub Brasília", dados.baixar_sondehub)
    etapa("SondeHub América do Sul", dados.baixar_sondehub, -15.0, -52.0, 3_000_000, dados.DADOS / "sondehub_brasil", 3)
    etapa("GFS análise (DF)", dados.baixar_gfs, dt.datetime(2026, 11, 22, 0), dt.datetime(2026, 12, 1, 12))
    etapa("GFS análise (Brasil)", dados.baixar_gfs, dt.datetime(2026, 11, 22, 0), dt.datetime(2026, 12, 1, 12),
          pasta=dados.DADOS / "gfs_brasil", caixa=(8.0, -38.0, -78.0, -32.0))
    for ano in range(2015, 2027):
        etapa(f"ERA5 {ano}", dados.baixar_era5, dt.date(ano, 1, 1), min(dt.date(ano, 12, 31), dt.date(2026, 11, 23)))
    etapa("IGRA Brasília", igra.processar)
    etapa("voos Brasília (para as previsões)", voos.processar_todos)
    etapa("GFS previsões 24–120 h", dados.baixar_gfs_antecedencia)
    etapa("GFS 48 h 2025–2026 (ML)", dados.baixar_gfs_mos)
    # 2. processamento e validação
    etapa("voos Brasília", voos.processar_todos)
    etapa("voos Brasil", voos.processar_todos, "sondehub_brasil", "voos_brasil", ventos.orografia("gfs_brasil"))
    etapa("validação Brasília", validacao.rodar)
    etapa("erro × antecedência", validacao.antecedencia)
    etapa("validação nacional", validacao_brasil.rodar)
    # 3. ML, climatologia e SIG
    etapa("ML (ERA5)", ml.avaliar, "era5")
    etapa("ML (GFS 48 h)", ml.avaliar, "gfs")
    etapa("climatologia 2025 (diário × mensal)", climatologia.rodar)
    etapa("climatologia 2015–2025", climatologia.rodar_multianual)
    etapa("perfil de vento", climatologia.perfil_vento_mensal, list(range(2015, 2026)))
    etapa("camadas SIG", risco.construir_camadas)
    etapa("risco H3", risco.rodar)
    figuras()


def figuras():
    from . import graficos, site

    etapa("figuras e mapas", graficos.rodar)
    etapa("páginas do site", site.gerar)
    print("\nAgora: uv run quarto render relatorio")


if __name__ == "__main__":
    figuras() if "figuras" in sys.argv else tudo()
