"""Nombres en español de las selecciones (en Gold están en inglés)."""

NOMBRES_ES = {
    "Albania": "Albania",
    "Austria": "Austria",
    "Belgium": "Bélgica",
    "Croatia": "Croacia",
    "Czech Republic": "República Checa",
    "Denmark": "Dinamarca",
    "England": "Inglaterra",
    "France": "Francia",
    "Georgia": "Georgia",
    "Germany": "Alemania",
    "Hungary": "Hungría",
    "Italy": "Italia",
    "Netherlands": "Países Bajos",
    "Poland": "Polonia",
    "Portugal": "Portugal",
    "Romania": "Rumanía",
    "Scotland": "Escocia",
    "Serbia": "Serbia",
    "Slovakia": "Eslovaquia",
    "Slovenia": "Eslovenia",
    "Spain": "España",
    "Switzerland": "Suiza",
    "Turkey": "Turquía",
    "Ukraine": "Ucrania",
    # Eliminatorias del Mundial 2022 (ADR 0020) que no jugaron la Euro.
    "Argentina": "Argentina",
    "Australia": "Australia",
    "Brazil": "Brasil",
    "Japan": "Japón",
    "Morocco": "Marruecos",
    "Senegal": "Senegal",
    "South Korea": "Corea del Sur",
    "United States": "Estados Unidos",
}

# Fases de StatsBomb, en español.
FASES_ES = {
    "Group Stage": "Fase de grupos",
    "Round of 16": "Octavos de final",
    "Quarter-finals": "Cuartos de final",
    "Semi-finals": "Semifinal",
    "3rd Place Final": "Tercer puesto",
    "Final": "Final",
}


def nombre_es(nombre):
    """El nombre en español de una selección de Gold; el mismo si no está."""
    return NOMBRES_ES.get(nombre, nombre)
