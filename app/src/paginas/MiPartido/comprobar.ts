/**
 * Aviso rápido, en el navegador, de que un fichero parece de StatsBomb Open Data (T1302).
 * Es solo un aviso para no esperar a la subida: la validación de verdad es la del servidor
 * (Pandera, ADR 0010). Devuelven el aviso en español, o `null` si todo parece bien.
 */

/** Límite por fichero del servidor (ADR 0010). */
export const MAX_BYTES = 20 * 1024 * 1024

/** Campos que debe tener cada evento de `events/<id>.json`. */
export const CAMPOS_EVENTO = ['id', 'type', 'period', 'minute', 'team'] as const

/** Campos que debe tener cada selección de `lineups/<id>.json`. */
export const CAMPOS_ALINEACION = ['team_id', 'team_name', 'lineup'] as const

function leerLista(texto: string): { lista: unknown[] } | { aviso: string } {
  let datos: unknown
  try {
    datos = JSON.parse(texto)
  } catch {
    return { aviso: 'No es un JSON válido.' }
  }
  if (!Array.isArray(datos)) return { aviso: 'Debe ser una lista, y este JSON no lo es.' }
  if (datos.length === 0) return { aviso: 'La lista está vacía.' }
  return { lista: datos }
}

/** El primer elemento al que le falta alguno de los campos, para decir cuál. */
function faltante(lista: unknown[], campos: readonly string[]): string | null {
  for (const [posicion, elemento] of lista.entries()) {
    if (typeof elemento !== 'object' || elemento === null || Array.isArray(elemento))
      return `El elemento ${posicion + 1} no es un objeto.`
    const falta = campos.find((campo) => !(campo in elemento))
    if (falta) return `Al elemento ${posicion + 1} le falta el campo «${falta}».`
  }
  return null
}

function comprobar(
  texto: string,
  campos: readonly string[],
  que: string,
  bytes?: number,
  origen = 'StatsBomb Open Data',
): string | null {
  if (bytes !== undefined && bytes > MAX_BYTES)
    return `Ocupa más de ${MAX_BYTES / (1024 * 1024)} MB, el máximo de cada fichero.`
  const leida = leerLista(texto)
  if ('aviso' in leida) return leida.aviso
  const aviso = faltante(leida.lista, campos)
  return aviso ? `${aviso} ¿Es el fichero de ${que} de ${origen}?` : null
}

/** Campos de cada evento de Wyscout (v2) y de cada jugador de `players`. */
export const CAMPOS_EVENTO_WYSCOUT = ['eventName', 'teamId', 'matchPeriod'] as const
export const CAMPOS_JUGADOR_WYSCOUT = ['wyId'] as const

/** Los eventos del partido de Wyscout: lista con `eventName`, `teamId` y `matchPeriod`. */
export const comprobarEventosWyscout = (texto: string, bytes?: number): string | null =>
  comprobar(texto, CAMPOS_EVENTO_WYSCOUT, 'eventos', bytes, 'Wyscout')

/** `players` de Wyscout: lista de jugadores con `wyId`. */
export const comprobarJugadoresWyscout = (texto: string, bytes?: number): string | null =>
  comprobar(texto, CAMPOS_JUGADOR_WYSCOUT, 'jugadores', bytes, 'Wyscout')

/** La entrada de `matches` del partido: un objeto con `teamsData` (o una lista con solo esa). */
export function comprobarPartidoWyscout(texto: string, bytes?: number): string | null {
  if (bytes !== undefined && bytes > MAX_BYTES)
    return `Ocupa más de ${MAX_BYTES / (1024 * 1024)} MB, el máximo de cada fichero.`
  let datos: unknown
  try {
    datos = JSON.parse(texto)
  } catch {
    return 'No es un JSON válido.'
  }
  const entrada = Array.isArray(datos) && datos.length === 1 ? datos[0] : datos
  if (typeof entrada !== 'object' || entrada === null || Array.isArray(entrada))
    return 'Debe ser la entrada de «matches» de ese partido (un solo partido).'
  return 'teamsData' in entrada
    ? null
    : 'Le falta el campo «teamsData». ¿Es la entrada de «matches» de Wyscout?'
}

/** `events/<id>.json`: lista de eventos con `id`, `type`, `period`, `minute` y `team`. */
export const comprobarEventos = (texto: string, bytes?: number): string | null =>
  comprobar(texto, CAMPOS_EVENTO, 'eventos', bytes)

/** `lineups/<id>.json`: lista de dos selecciones con su plantilla. */
export const comprobarAlineaciones = (texto: string, bytes?: number): string | null =>
  comprobar(texto, CAMPOS_ALINEACION, 'alineaciones', bytes)
