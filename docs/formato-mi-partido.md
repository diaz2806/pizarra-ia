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
| Wyscout | 0-100 en los dos ejes | No directo (se deduce) | No (los tiros salen sin xG) | Hecho (`pizarra/ingesta/adaptadores/wyscout.py`; la lectura para entrenar el xT sigue en `pizarra/ingesta/wyscout.py`) |
| Opta | 0-100 en los dos ejes | No (se deduce) | Sí, en los feeds que lo incluyen | Más adelante |

### Wyscout → StatsBomb

`adaptar_partido(eventos, partido, jugadores)` recibe los eventos de un partido de Wyscout v2, su entrada de `matches` (con `teamsData`) y `players`, y devuelve los eventos y las alineaciones con la forma de StatsBomb que espera `ingerir_subido`, más un contador de lo descartado.

| Wyscout (`eventName` / `subEventName`) | StatsBomb | Notas |
| --- | --- | --- |
| `Pass` (todos los subtipos) | `Pass` | Fin del pase: la segunda posición. Etiqueta 1802 (impreciso): `pass.outcome` = `Incomplete`. Etiqueta 1801 (preciso): completo |
| `Free Kick` / `Corner`, `Free kick`, `Free kick cross`, `Goal kick`, `Throw in` | `Pass` | Tipo de jugada en `pass.type` (`Corner`, `Free Kick`, `Goal Kick`, `Throw-in`) y en `play_pattern` |
| `Free Kick` / `Free kick shot`, `Penalty` | `Shot` | `shot.type` = `Free Kick` o `Penalty` |
| `Shot` | `Shot` | Etiqueta 101: `Goal`; 1801: `Saved`; 2101: `Blocked`; si no, `Off T`. Sin `shot.statsbomb_xg` |
| `Duel` / `Ground defending duel` con la etiqueta 703 (ganado) | `Duel` de tipo `Tackle` | Cuenta en el PPDA. Los demás duelos (aéreos, de ataque, perdidos) se descartan |
| `Interception` o cualquier otro evento con la etiqueta 1401 | `Interception` | Cuenta en el PPDA |
| `Others on the ball` / `Clearance` | `Clearance` | `pizarra/metricas/presion.py` no la cuenta en el PPDA: solo `Tackle`, `Interception`, `Foul Committed` y `Ball Recovery` |
| `Foul` | `Foul Committed` | Etiquetas 1701, 1702 y 1703: tarjeta roja, amarilla y segunda amarilla |
| Cualquier otro (`Interruption`, `Save attempt`, `Offside`, `Touch`…) | Se descarta | Se cuenta en el log y en el contador que devuelve el adaptador |

Otras reglas:

- **Coordenadas:** `x` × 120 / 100 e `y` × 80 / 100, el mismo sentido de ataque. Un evento sin posición o con una fuera del campo se descarta (y se cuenta).
- **Tiempo:** `eventSec` son segundos desde el inicio de la parte. Minuto = inicio de la parte (0, 45, 90, 105) + `eventSec` / 60.
- **Receptor:** el jugador del siguiente evento del mismo equipo, si cae en los 5 s siguientes, el pase fue preciso y no es el mismo pasador. Si no, ninguno.
- **Titulares:** `matches[].teamsData[...].formation.lineup`, que pasan a un `Starting XI` por equipo (el local primero). La formación sale de contar defensas, medios y delanteros (`role.code2`): 4-4-2 es 442. El puesto es el general del jugador, no el del partido, y el dorsal queda a 0.
- **Cambios:** `formation.substitutions` (`playerIn`, `playerOut`, `minute`) pasan a eventos `Substitution`. Un cambio en el minuto 45 o después cuenta en la segunda parte.
- **Nombres de equipo:** los de `equipos` (`{id: nombre}`) o, si no, los de `label` (`«Local - Visitante, 1-0»`).

## Comprobar antes de subir

`POST /api/mi-partido/comprobar` lee los ficheros, dice qué formato ha detectado y, con la tabla «Qué necesita cada métrica», qué métricas se podrán calcular y cuáles no. No guarda nada; la página lo llama al elegir los ficheros.

## Identificadores

- **Partido:** el que sube la API, desde 2.000.000.000 (siempre por debajo de 2³¹−1). El id que traiga el fichero no se usa.
- **Equipo y jugador de Wyscout:** se desplazan 1.000.000.000 para no coincidir con un id de StatsBomb (`DESPLAZAMIENTO_IDS`).
- **Evento:** se renumera con ids nuevos y deterministas, porque `gold.evento.id` es único en toda Gold.

Las razones están en el [ADR 0014](adr/0014-partidos-subidos-wyscout-y-comprobacion.md), que sustituye los puntos de formato e identificadores del [ADR 0010](adr/0010-partidos-subidos.md).

## La tanda de penaltis

La parte (`periodo`) 5 es la tanda. No cuenta como juego: queda fuera del marcador de goles, de los tiros, del xT y de los estilos. Si el partido tiene tanda, el marcador de la app enseña sus goles aparte (`penaltis_local` y `penaltis_visitante`). En Wyscout, el periodo `P` pasa a la parte 5.

## Licencia

Los datos de un proveedor comercial van con licencia. Se pueden analizar para el club que los compra, pero no publicarse en la demo. StatsBomb Open Data es abierto con atribución, y por eso la Euro 2024 se puede enseñar.
