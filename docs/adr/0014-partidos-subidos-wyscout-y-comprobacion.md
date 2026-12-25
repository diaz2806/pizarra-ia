# ADR 0014: «Mi partido» con Wyscout, comprobación previa y rangos de ids

Estado: Aceptado (2026-12-26). Sustituye los puntos de **formato admitido** y de **identificadores** del [ADR 0010](0010-partidos-subidos.md) y amplía su API. El resto del 0010 (tablas de Gold con `gold.partido.origen`, transacción única, límites, seguridad) sigue vigente. El 0010 no se edita: está aceptado y en uso.

## Contexto
El ADR 0010 se escribió cuando el único formato admitido era el de StatsBomb Open Data. Después se añadieron un adaptador de Wyscout, una comprobación previa y una protección contra CSRF, y quedó una frase del 0010 desactualizada («el único formato admitido es el de StatsBomb»). Además, un partido de Wyscout trae ids de equipo y de jugador (`wyId`) que pueden coincidir con ids de StatsBomb.

## Decisión

### Formatos
Se admiten **StatsBomb** (`events/<id>.json` y `lineups/<id>.json`) y **Wyscout v2** (eventos, su entrada de `matches` y `players`). El campo `formato` de `POST /api/mi-partido` elige uno. Wyscout pasa por `pizarra/ingesta/adaptadores/wyscout.py`, que lo convierte a eventos de StatsBomb; de ahí en adelante es el mismo camino que el 0010. Las reglas de conversión están en [`docs/formato-mi-partido.md`](../formato-mi-partido.md).

- Wyscout **no trae xG**: sus tiros salen «sin xG» (nulo) y no se inventa un valor.
- Los goles en propia puerta se convierten a `Own Goal For` / `Own Goal Against`.
- Lo que el adaptador descarta (eventos sin posición, tipos sin equivalente) se cuenta y se registra.
- Los datos de un proveedor comercial no se publican en la demo (licencia).

### Comprobación previa
`POST /api/mi-partido/comprobar` lee los ficheros, detecta el formato y dice qué métricas se podrán calcular y cuáles no. **No guarda nada.**

### Identificadores
- **Partido:** desde 2.000.000.000 (como en el 0010), por debajo de 2³¹−1.
- **Equipo y jugador de Wyscout:** se desplazan 1.000.000.000 (`DESPLAZAMIENTO_IDS`), para que un `wyId` no herede el nombre ni la selección de un id de StatsBomb al cargar en Gold (`ON CONFLICT DO NOTHING`). Sigue cabiendo en 32 bits.
- **Evento:** `gold.evento.id` es único en toda Gold, así que `subida.py` renombra siempre los ids de evento de un partido subido con ids nuevos y deterministas, y nunca ocupa los de la Euro.

### Escrituras desde la app
`POST` y `DELETE` de `/api/mi-partido` solo se aceptan si `Origin` es la app o el propio servidor (protección contra CSRF) y usan `PIZARRA_DB_URL_ESCRITURA`.

## Consecuencias
+ Un partido de Wyscout tiene replay, Vestuario, Analista e informe como uno de StatsBomb, con sus tiros «sin xG».
+ Un `wyId` nunca confunde a un jugador subido con uno de la Euro.
- Sin xG, el xG de un partido de Wyscout no es comparable con el de la Euro. Si la página avisa de los tiros sin xG, y si el adaptador registra los descartados, queda por decidir.
- Sin probar aún con un partido real de Wyscout (ver `docs/entrega-pendiente.md`).
