/** Cómo se rotula y se pinta cada selección. La clave es su nombre en Gold. */
export interface Seleccion {
  nombre: string
  sigla: string
  color: string
  secundario: string
  /** Grupo de la Euro 2024. Ni Gold ni StatsBomb Open Data lo traen. */
  grupo: 'A' | 'B' | 'C' | 'D' | 'E' | 'F'
}

const seleccion = (
  nombre: string,
  sigla: string,
  grupo: Seleccion['grupo'],
  color: string,
  secundario: string,
): Seleccion => ({ nombre, sigla, grupo, color, secundario })

export const SELECCIONES: Record<string, Seleccion> = {
  Germany: seleccion('Alemania', 'GER', 'A', '#E6E9EE', '#D4283C'),
  Scotland: seleccion('Escocia', 'SCO', 'A', '#3F6FD1', '#E6E9EE'),
  Hungary: seleccion('Hungría', 'HUN', 'A', '#CE2939', '#477050'),
  Switzerland: seleccion('Suiza', 'SUI', 'A', '#E0302A', '#E6E9EE'),
  Spain: seleccion('España', 'ESP', 'B', '#D4283C', '#F1BF00'),
  Croatia: seleccion('Croacia', 'CRO', 'B', '#E4414F', '#3F6FD1'),
  Italy: seleccion('Italia', 'ITA', 'B', '#2F7DE1', '#E6E9EE'),
  Albania: seleccion('Albania', 'ALB', 'B', '#DA291C', '#E6E9EE'),
  Slovenia: seleccion('Eslovenia', 'SVN', 'C', '#E6E9EE', '#3F6FD1'),
  Denmark: seleccion('Dinamarca', 'DEN', 'C', '#C8102E', '#E6E9EE'),
  Serbia: seleccion('Serbia', 'SRB', 'C', '#C6363C', '#3F6FD1'),
  England: seleccion('Inglaterra', 'ENG', 'C', '#E6E9EE', '#CE1124'),
  Poland: seleccion('Polonia', 'POL', 'D', '#E6E9EE', '#DC143C'),
  Netherlands: seleccion('Países Bajos', 'NED', 'D', '#F36C21', '#E6E9EE'),
  Austria: seleccion('Austria', 'AUT', 'D', '#ED2939', '#E6E9EE'),
  France: seleccion('Francia', 'FRA', 'D', '#3F6FD1', '#E6E9EE'),
  Belgium: seleccion('Bélgica', 'BEL', 'E', '#E30613', '#FDDA24'),
  Slovakia: seleccion('Eslovaquia', 'SVK', 'E', '#2F6FC0', '#E6E9EE'),
  Romania: seleccion('Rumanía', 'ROU', 'E', '#FCD116', '#3F6FD1'),
  Ukraine: seleccion('Ucrania', 'UKR', 'E', '#FFD700', '#2F7DE1'),
  Turkey: seleccion('Turquía', 'TUR', 'F', '#E30A17', '#E6E9EE'),
  Georgia: seleccion('Georgia', 'GEO', 'F', '#E6E9EE', '#DA291C'),
  Portugal: seleccion('Portugal', 'POR', 'F', '#B5202E', '#2E8B57'),
  'Czech Republic': seleccion('Chequia', 'CZE', 'F', '#D7141A', '#3F6FD1'),
}

export function datosSeleccion(nombre: string): Seleccion | undefined {
  return SELECCIONES[nombre]
}

/**
 * Siglas de un equipo que no está en `SELECCIONES` (un club, una selección que no jugó la
 * Euro): las iniciales si el nombre tiene varias palabras («Real Madrid» → RM) y, si es una
 * sola, sus tres primeras letras («Boca» → BOC). Sin acentos, en mayúsculas.
 */
export function siglaDeNombre(nombre: string): string {
  const limpio = nombre
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^\p{L}\p{N}\s]/gu, ' ')
    .toUpperCase()
  const palabras = limpio.split(/\s+/).filter(Boolean)
  if (palabras.length === 0) return '?'
  if (palabras.length === 1) return palabras[0]!.slice(0, 3)
  return palabras
    .slice(0, 3)
    .map((palabra) => palabra[0])
    .join('')
}

export function sigla(nombre: string): string {
  return datosSeleccion(nombre)?.sigla ?? siglaDeNombre(nombre)
}

export function nombreSeleccion(nombre: string): string {
  return datosSeleccion(nombre)?.nombre ?? nombre
}

/** Distancia entre dos colores `#RRGGBB`, para saber si se confunden. */
function distancia(a: string, b: string): number {
  const canales = (color: string) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16))
  const otro = canales(b)
  return Math.hypot(...canales(a).map((valor, i) => valor - otro[i]!))
}

/** Color del texto que se lee encima de `color`. */
export function textoSobre(color: string): string {
  if (!color.startsWith('#')) return 'var(--estadio)'
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16))
  return 0.299 * r! + 0.587 * g! + 0.114 * b! > 140 ? 'var(--estadio)' : 'var(--cal)'
}

/** Color por defecto de un equipo sin datos: ámbar el local y cian el visitante, distintos entre sí. */
export const COLOR_LOCAL_POR_DEFECTO = '#E8A33D'
export const COLOR_VISITANTE_POR_DEFECTO = '#4FB0C6'

/** Colores de un partido: si chocan, la visitante usa el secundario. */
export function coloresPartido(local: string, visitante: string): [string, string] {
  const a = datosSeleccion(local)
  const b = datosSeleccion(visitante)
  if (!a && !b) return [COLOR_LOCAL_POR_DEFECTO, COLOR_VISITANTE_POR_DEFECTO]
  // Solo uno es conocido: el otro toma el color por defecto de su lado, salvo que se parezca.
  if (!a) {
    const otro = distancia(COLOR_LOCAL_POR_DEFECTO, b!.color) < 90
    return [otro ? COLOR_VISITANTE_POR_DEFECTO : COLOR_LOCAL_POR_DEFECTO, b!.color]
  }
  if (!b) {
    const otro = distancia(COLOR_VISITANTE_POR_DEFECTO, a.color) < 90
    return [a.color, otro ? COLOR_LOCAL_POR_DEFECTO : COLOR_VISITANTE_POR_DEFECTO]
  }
  return [a.color, distancia(a.color, b.color) < 90 ? b.secundario : b.color]
}
