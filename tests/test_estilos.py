import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from pizarra.metricas.estilos import agrupar_estilos, etiqueta_estilo  # noqa: E402


def _rasgos():
    rng = np.random.default_rng(1)
    presion = pd.DataFrame({
        "seleccion": [f"P{i}" for i in range(6)],
        "ppda": 7 + rng.normal(0, 0.3, 6),
        "altura_recuperacion": 55 + rng.normal(0, 1, 6),
        "field_tilt": 65 + rng.normal(0, 1, 6),
        "pases": 600 + rng.normal(0, 10, 6),
    })
    bloque_bajo = pd.DataFrame({
        "seleccion": [f"B{i}" for i in range(6)],
        "ppda": 15 + rng.normal(0, 0.3, 6),
        "altura_recuperacion": 38 + rng.normal(0, 1, 6),
        "field_tilt": 35 + rng.normal(0, 1, 6),
        "pases": 350 + rng.normal(0, 10, 6),
    })
    return pd.concat([presion, bloque_bajo], ignore_index=True)


def test_separa_dos_grupos_claros():
    res = agrupar_estilos(_rasgos(), k=2, semilla=0)
    grupo = dict(zip(res["seleccion"], res["grupo"]))
    assert len({grupo[f"P{i}"] for i in range(6)}) == 1
    assert len({grupo[f"B{i}"] for i in range(6)}) == 1
    assert grupo["P0"] != grupo["B0"]


def test_determinista_con_semilla():
    a = agrupar_estilos(_rasgos(), k=2, semilla=3)
    b = agrupar_estilos(_rasgos(), k=2, semilla=3)
    pd.testing.assert_frame_equal(a, b)


def test_estandariza_la_escala():
    # Cambiar de escala un rasgo no cambia los grupos.
    base = _rasgos()
    escalado = base.assign(pases=base["pases"] * 1000)
    a = agrupar_estilos(base, k=2)["grupo"].tolist()
    b = agrupar_estilos(escalado, k=2)["grupo"].tolist()
    assert a == b


def test_etiqueta_describe_los_centroides():
    res = agrupar_estilos(_rasgos(), k=2, semilla=0)
    cent = res.attrs["centroides"]
    g_presion = int(res.loc[res["seleccion"] == "P0", "grupo"].iloc[0])
    g_bajo = int(res.loc[res["seleccion"] == "B0", "grupo"].iloc[0])
    assert "presiona mucho" in etiqueta_estilo(g_presion, cent)
    assert "presiona poco" in etiqueta_estilo(g_bajo, cent)
    assert "cede el campo" in etiqueta_estilo(g_bajo, cent)


def test_k_invalido():
    with pytest.raises(ValueError):
        agrupar_estilos(_rasgos(), k=50)
