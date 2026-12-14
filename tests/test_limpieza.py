"""Lo que se convertiría en un enlace sale del texto del modelo."""

import pytest

from pizarra.agentes.limpieza import sin_enlaces


@pytest.mark.parametrize(
    "texto, limpio",
    [
        (
            "- [Enlace al partido: http://ejemplo.invalid](http://ejemplo.invalid)",
            "- Enlace al partido: ",
        ),
        ("Mira www.ejemplo.com.", "Mira ."),
        ("Escribe a alguien@ejemplo.com", "Escribe a "),
        ("Es <https://x.invalid/a>", "Es "),
        ("postgresql+psycopg://lector:x@localhost/pizarra", ""),
        ("Sin enlaces:\n- 16 tiros", "Sin enlaces:\n- 16 tiros"),
    ],
)
def test_quita_enlaces_y_direcciones(texto, limpio):
    assert sin_enlaces(texto) == limpio
