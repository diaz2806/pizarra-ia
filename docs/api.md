# API de TacticFox (Pizarra IA)

<!-- Generado por scripts/generar_doc_api.py: no lo edites a mano. -->

TacticFox · versión 0.1.0. Para regenerar este documento: `python scripts/generar_doc_api.py`.

## `GET /api/directo`

Partidos en directo y grabados, con estado, minuto y marcador (ADR 0015).

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera

## `GET /api/directo/{partido_id}/flujo`

Server-Sent Events de un partido en directo, hasta que acaba.

Los mismos mensajes que el replay (`evento`, `alerta`, `explicacion`, `fin`)
más `estado` (`{"estado", "minuto"}` en cada lectura) y `estadisticas` (la
instantánea de totales, cuando cambia). Termina con `fin` al llegar a un estado
final (`FT`, `AET`, `PEN`); hay que cerrar la conexión entonces.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/mi-partido`

Los partidos que ha subido el usuario.

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera

## `POST /api/mi-partido`

Sube un partido propio (ADR 0010) y devuelve `{partido_id}`.

`formato=statsbomb` (por defecto): `eventos` (`events/<id>.json`) y `alineaciones`
(`lineups/<id>.json`). `formato=wyscout`: `eventos` (los del partido), `partido` (su
entrada de `matches`) y `jugadores` (`players`); pasan por `de_wyscout` y después por
`ingerir_subido`. Más los datos del formulario.

**Cuerpo** (obligatorio)

- `multipart/form-data`: `Body_subir_partido_api_mi_partido_post`
  - `eventos`: texto (obligatorio)
  - `alineaciones`: texto o nulo (opcional)
  - `partido`: texto o nulo (opcional)
  - `jugadores`: texto o nulo (opcional)
  - `formato`: texto (opcional)
  - `local`: texto (opcional)
  - `visitante`: texto (opcional)
  - `fecha`: texto (opcional)
  - `competicion`: texto (opcional)

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `POST /api/mi-partido/comprobar`

Comprueba los ficheros de un partido propio sin guardar nada (T2102).

Detecta el formato (StatsBomb o Wyscout) y devuelve `{formato, equipos, eventos,
metricas}`, con cada métrica `calculable` o no y su `motivo`. No escribe en Gold
ni en disco; un fichero que no vale es un 422.

**Cuerpo** (obligatorio)

- `multipart/form-data`: `Body_comprobar_partido_api_mi_partido_comprobar_post`
  - `eventos`: texto (obligatorio)
  - `alineaciones`: texto o nulo (opcional)
  - `partido`: texto o nulo (opcional)
  - `jugadores`: texto o nulo (opcional)

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `DELETE /api/mi-partido/{partido_id}`

Borra un partido subido. Los de la Euro no se pueden borrar.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos`

Partidos por fecha; `fase` como en StatsBomb (`Group Stage`, `Final`…).

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `fase` | query | texto o nulo | no |  |  |
| `torneo` | query | texto | no | `euro2024` |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}`

Fecha, fase, selecciones y marcador.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/colocacion`

Dónde se colocó cada jugador con balón y sin él (posición media y dibujo) entre
`desde` y `hasta` de `periodo`, con el seguimiento (ADR 0020). Como mucho 1200 s.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `periodo` | query | entero | no | `1` |  |
| `desde` | query | número | no | `0` |  |
| `hasta` | query | número | no | `900` |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `POST /api/partidos/{partido_id}/explicar`

Explicación del Analista de una alerta, con fuentes y veredicto.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Cuerpo** (obligatorio)

- `application/json`: `AlertaPedida`
  - `minuto`: entero (obligatorio)
  - `segundo`: entero (obligatorio)
  - `tipo`: texto (obligatorio)
  - `seleccion`: texto (obligatorio)
  - `periodo`: entero o nulo (opcional)

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/fisico`

Lo que corrió cada jugador: distancia, velocidad punta y sprints (ADR 0020).

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/foto-360/{evento_id}`

Foto 360 de un evento: jugadores visibles (sin nombre) y área visible.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `evento_id` | path | texto | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/fotos-360`

Fotos 360 de los eventos entre los minutos `desde` y `hasta` (incluidos).

Como mucho 10 minutos de diferencia. Un partido sin 360 responde `datos` vacío
y un `aviso`.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `desde` | query | entero | sí |  |  |
| `hasta` | query | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/informe`

Informe en Markdown: el de `informes/` o, si no está, uno nuevo que se guarda.

Con `regenerar=true` se vuelve a generar aunque ya exista.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `regenerar` | query | booleano | no | `False` |  |

**Respuesta**

- `200`: Successful Response
  - `text/plain`: texto
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/informe/datos`

El informe por secciones y en JSON, cada una con su `fuente`.

Nunca llama al modelo: `texto` es el Markdown ya guardado en `informes/` y, si
aún no se ha generado, queda vacío (el informe se genera en `/informe`).

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/jugadores/{jugador_id}`

Un jugador en el partido: minutos, cifras, xT y sus acciones con posición.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `jugador_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/jugadores/{jugador_id}/seguimiento`

Un jugador en el seguimiento (ADR 0020): por dónde anduvo y lo que corrió.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `jugador_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/metricas`

Métricas del partido y por tramos, cada una con su fuente.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `POST /api/partidos/{partido_id}/pregunta`

Respuesta del Analista a una pregunta, con fuentes y veredicto.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Cuerpo** (obligatorio)

- `application/json`: `Pregunta`
  - `texto`: texto (obligatorio)

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `POST /api/partidos/{partido_id}/pregunta/flujo`

La misma respuesta, como SSE: antes, lo que va haciendo el Analista.

Mensajes `progreso` (ver `Analista`), y al final `respuesta` o `error`.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Cuerpo** (obligatorio)

- `application/json`: `Pregunta`
  - `texto`: texto (obligatorio)

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/presion-al-recibir`

Presión al recibir de cada selección y jugador (ADR 0018).

Un partido sin 360 responde `datos` vacío y un `aviso`.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/presiones`

Las presiones destacadas del partido: 3 o más rivales sobre quien lleva el balón,
con si lo recuperaron (ADR 0020).

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/red-pases/{seleccion}`

Red de pases de una selección, por nombre (`Spain`) o id, con dorsales.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `seleccion` | path | texto | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/replay`

Server-Sent Events del partido a partir del minuto `desde`.

Envía un `evento` por cada evento, una `alerta` detrás del que la provoca y
un `fin` al acabar: al recibirlo hay que cerrar la conexión, o `EventSource`
volverá a empezar. Si el Analista es proactivo, explica solo cada alerta y,
cuando la explicación está verificada, la manda como `explicacion`
(`{"alerta": ..., "respuesta": ...}`).

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `velocidad` | query | número | no | `30` |  |
| `desde` | query | entero | no | `0` |  |

**Respuesta**

- `200`: Successful Response
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/rivales-superados`

Rivales superados por los pases de cada selección y jugador (ADR 0018).

Un partido sin 360 responde `datos` vacío y un `aviso`.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/seguimiento`

Seguimiento de los 22 jugadores y el balón (ADR 0020) de `periodo` entre los
segundos de juego `desde` y `hasta`. Como mucho 300 segundos. Sin seguimiento, vacío
y con `aviso`.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |
| `periodo` | query | entero | no | `1` |  |
| `desde` | query | número | no | `0` |  |
| `hasta` | query | número | no | `60` |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/tiros`

Los tiros del partido con posición, xG y resultado, para el mapa de tiros.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/xt-jugadores`

Los 5 jugadores con más xT de cada selección, con apodo y dorsal.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/partidos/{partido_id}/xt-zonas`

xT generado por cada selección desde cada zona (12 x 8), para la capa Amenaza.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `partido_id` | path | entero | sí |  |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/salud`

`{"estado": "ok"}`, o `{"estado": "aviso", "aviso": ...}` si la base no está al día.

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera

## `GET /api/selecciones/{seleccion}/estilo`

Estilo de juego de la selección en el torneo, con las que se le parecen.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `seleccion` | path | texto | sí |  |  |
| `torneo` | query | texto | no | `euro2024` |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/selecciones/{seleccion}/informe`

Informe de la selección en Markdown (nombre o id), guardado en `informes/`.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `seleccion` | path | texto | sí |  |  |
| `regenerar` | query | booleano | no | `False` |  |
| `torneo` | query | texto | no | `euro2024` |  |

**Respuesta**

- `200`: Successful Response
  - `text/plain`: texto
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/selecciones/{seleccion}/rival`

«Preparar rival»: ficha de la selección con recomendaciones, en Markdown.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `seleccion` | path | texto | sí |  |  |
| `regenerar` | query | booleano | no | `False` |  |
| `torneo` | query | texto | no | `euro2024` |  |

**Respuesta**

- `200`: Successful Response
  - `text/plain`: texto
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/torneo/goleadores`

Los máximos goleadores del torneo, con el xG de sus tiros.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `limite` | query | entero | no | `10` |  |
| `torneo` | query | texto | no | `euro2024` |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `POST /api/torneo/pregunta`

Respuesta del Analista a una pregunta sobre todo el torneo.

**Cuerpo** (obligatorio)

- `application/json`: `Pregunta`
  - `texto`: texto (obligatorio)

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `POST /api/torneo/pregunta/flujo`

Como `/api/partidos/{partido_id}/pregunta/flujo`, sobre todo el torneo.

**Cuerpo** (obligatorio)

- `application/json`: `Pregunta`
  - `texto`: texto (obligatorio)

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/torneo/ranking`

Una fila por selección con sus cifras de todo el torneo, de más a menos goles.

**Parámetros**

| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- | --- |
| `torneo` | query | texto | no | `euro2024` |  |

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
- `422`: error de validación (`HTTPValidationError`)

## `GET /api/torneos`

Los torneos que hay (`origen` es el valor de `?torneo=`), la Euro primero.

**Respuesta**

- `200`: Successful Response
  - `application/json`: cualquiera
