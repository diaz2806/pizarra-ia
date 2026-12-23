# Qué tiene que traer el fichero de un partido para analizarlo

TacticFox no usa vídeo: analiza los **eventos** del partido (cada pase, tiro, presión…, con su posición y su minuto). Los equipos profesionales reciben esos datos de proveedores como StatsBomb (Hudl), Opta (Stats Perform) o Wyscout (Hudl). Este documento dice qué campos hacen falta y para qué se usa cada uno.

## Del partido

- Los dos equipos y la fecha.
- Alineaciones: jugador, dorsal, posición, si fue titular y la formación inicial.
- Cambios: quién entra, quién sale y en qué minuto.

## De cada evento

| Campo | Para qué se usa |
| --- | --- |
| Identificador, orden, parte, minuto y segundo | Replay, tramos de 15 minutos y alertas del Observador |
| Equipo y jugador | Todo lo que va por selección o por jugador |
| Tipo de acción (pase, tiro, presión, recuperación, falta, conducción…) | Saber qué se mide |
| Posición `x`, `y` y el sistema de coordenadas del proveedor | Field tilt, altura de recuperación, mapa de tiros, capa Amenaza |
| Posición final de pases y conducciones | xT y red de pases |
| Resultado (pase completado o fallado; tiro a gol, parado o fuera) | Acierto de pase, goles, tiros a puerta |
| Receptor del pase | Red de pases |
| xG de cada tiro | xG, ocasión más clara, goles frente a lo esperado |
| Cambios de sistema | Alerta `cambio_sistema` |

## Qué necesita cada métrica (`pizarra/metricas/`)

| Métrica | Necesita | Si falta |
| --- | --- | --- |
| PPDA | Pases y acciones defensivas (entradas, intercepciones, faltas) con posición | No se calcula |
| Field tilt | Pases completados con posición | No se calcula |
| xT | Pases y conducciones con inicio y fin; la rejilla entrenada con Wyscout (ADR 0006) | No se calcula |
| xG | El xG del proveedor en cada tiro | Se muestran los tiros sin xG. Un modelo de xG propio queda como trabajo futuro |
| Red de pases | Pasador y receptor | Hay que deducir el receptor del evento siguiente (Opta) |
| Altura de recuperación | Recuperaciones con posición | No se calcula |

## Formatos

Cada proveedor tiene su formato. La forma de añadir uno es un **adaptador** que convierte su fichero a Silver (el formato interno validado con Pandera). Del pipeline en adelante no cambia nada.

| Proveedor | Campo | Receptor del pase | xG | Estado |
| --- | --- | --- | --- | --- |
| StatsBomb | 120 × 80 | Sí | Sí | Lote 13 (`events/<id>.json` + `lineups/<id>.json`) |
| Wyscout | 0-100 en los dos ejes | No directo | Según versión | Siguiente adaptador: ya se lee para entrenar el xT (`pizarra/ingesta/wyscout.py`) |
| Opta | 0-100 en los dos ejes | No (se deduce) | Sí, en los feeds que lo incluyen | Más adelante |

## Licencia

Los datos de un proveedor comercial van con licencia. Se pueden analizar para el club que los compra, pero no publicarse en la demo. StatsBomb Open Data es abierto con atribución, y por eso la Euro 2024 se puede enseñar.
