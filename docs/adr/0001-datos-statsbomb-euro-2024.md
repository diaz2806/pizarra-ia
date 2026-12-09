# ADR 0001: Usar StatsBomb Open Data de la Euro 2024 como fuente principal

Estado: Aceptado (2026-12-09)

## Contexto
El proyecto necesita datos de eventos detallados (cada pase, tiro y presión) y gratuitos.
Los planes gratuitos de las APIs en directo no dan la temporada actual de LaLiga con detalle.

## Decisión
Usar StatsBomb Open Data, Euro 2024: 51 partidos con eventos y datos 360. El modo directo
queda como fase 3 opcional.

## Consecuencias
+ Datos ricos, abiertos y estables: los resultados son reproducibles.
+ Permite reproducir partidos como si fueran en directo (replay).
- Hay que citar a StatsBomb en el README y en la app.
- El directo necesitará otra fuente y un adaptador nuevo (`FuenteEventos`).
