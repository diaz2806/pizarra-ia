/**
 * El balón del campo vivo (T803): dónde está en cada instante del replay.
 *
 * Funciones puras, sin React: se prueban con `npm --prefix app run test`. Los eventos con
 * origen y destino (pase, conducción, tiro) llevan el balón de `(x, y)` a `(fin_x, fin_y)`;
 * el resto (recuperaciones, duelos…) no lo mueven. Las posiciones salen ya proyectadas al
 * campo (la visitante, invertida) con la función `proyectar` que se le pasa (`lados.punto`).
 */

/** Lo mínimo que se necesita de una jugada (`Jugada` de `useReplay` lo cumple). */
export interface JugadaBalon {
  t: number
  tipo: string
  seleccion: string
  jugador: string | null
  x: number | null
  y: number | null
  fin_x: number | null
  fin_y: number | null
}

export type Proyectar = (seleccion: string, x: number, y: number) => [number, number]

export interface EstadoBalon {
  x: number
  y: number
  /** Quién tiene el balón: el que pasa, conduce o tira. */
  seleccion: string
  jugador: string | null
}

/** Eventos que llevan el balón de un punto a otro. */
const MUEVEN = new Set(['Pass', 'Carry', 'Shot'])
/** Lo máximo que tarda en llegar, en segundos de juego: un pase largo, no una interrupción. */
export const MAX_VIAJE = 3
/** Si aún no se ha descargado el evento siguiente, lo que se supone que dura el viaje. */
const VIAJE_SIN_SIGUIENTE = 1.5
/** Cuánto se mira atrás o adelante buscando el evento que mueve el balón. */
const BUSQUEDA = 60

/** La estela dura 2 s de juego a ×1; a más velocidad crece para que siga viéndose (≈ 0,5 s reales). */
export const duracionEstela = (velocidad: number) => Math.max(2, velocidad * 0.5)

export function mueveElBalon(jugada: JugadaBalon): boolean {
  return (
    MUEVEN.has(jugada.tipo) &&
    jugada.x !== null &&
    jugada.y !== null &&
    jugada.fin_x !== null &&
    jugada.fin_y !== null
  )
}

/** Cuántas jugadas, ordenadas por `t`, han ocurrido ya (`t` incluido). */
function hasta(jugadas: JugadaBalon[], t: number): number {
  let [bajo, alto] = [0, jugadas.length]
  while (bajo < alto) {
    const medio = (bajo + alto) >> 1
    if (jugadas[medio]!.t <= t) bajo = medio + 1
    else alto = medio
  }
  return bajo
}

/**
 * El balón en el segundo de juego `t`: interpolado entre el origen y el destino del último
 * pase, conducción o tiro, y quieto en el destino hasta el evento siguiente. Devuelve
 * `undefined` si aún no ha ocurrido ninguno.
 */
export function posicionBalon(
  jugadas: JugadaBalon[],
  t: number,
  proyectar: Proyectar,
): EstadoBalon | undefined {
  const fin = hasta(jugadas, t)
  let i = fin - 1
  while (i >= 0 && fin - i <= BUSQUEDA && !mueveElBalon(jugadas[i]!)) i -= 1
  if (i < 0 || fin - i > BUSQUEDA) return undefined
  const jugada = jugadas[i]!

  let siguiente: JugadaBalon | undefined
  for (let j = fin; j < jugadas.length && j - fin < BUSQUEDA; j += 1) {
    if (mueveElBalon(jugadas[j]!)) {
      siguiente = jugadas[j]
      break
    }
  }
  // `t` cuenta segundos enteros: el siguiente evento que mueve el balón es siempre posterior.
  const viaje = siguiente ? Math.min(siguiente.t - jugada.t, MAX_VIAJE) : VIAJE_SIN_SIGUIENTE
  const avance = viaje > 0 ? Math.min(Math.max((t - jugada.t) / viaje, 0), 1) : 1

  const [x1, y1] = proyectar(jugada.seleccion, jugada.x!, jugada.y!)
  const [x2, y2] = proyectar(jugada.seleccion, jugada.fin_x!, jugada.fin_y!)
  return {
    x: x1 + (x2 - x1) * avance,
    y: y1 + (y2 - y1) * avance,
    seleccion: jugada.seleccion,
    jugador: jugada.jugador,
  }
}

/**
 * La polilínea de la estela: `puntos` posiciones del balón entre `t - duracion` y `t`, de la
 * más vieja a la más nueva. Sin las que aún no tenían balón y sin repetir el punto si el
 * balón estaba quieto.
 */
export function estela(
  jugadas: JugadaBalon[],
  t: number,
  duracion: number,
  proyectar: Proyectar,
  puntos = 10,
): [number, number][] {
  const linea: [number, number][] = []
  for (let k = 0; k < puntos; k += 1) {
    const estado = posicionBalon(jugadas, t - duracion * (1 - k / (puntos - 1)), proyectar)
    if (!estado) continue
    const ultimo = linea[linea.length - 1]
    if (!ultimo || ultimo[0] !== estado.x || ultimo[1] !== estado.y) linea.push([estado.x, estado.y])
  }
  return linea
}

/** Palabras que forman parte del apellido: «Le Normand», «de Jong». */
const PARTICULAS = new Set(['de', 'del', 'la', 'le', 'van', 'von', 'da', 'di', 'dos', 'el'])

/**
 * El apellido con el que se conoce al jugador. Los datos traen el nombre completo
 * («Mikel Oyarzabal Ugarte»): con dos palabras es la última; con más, el primer apellido
 * (el penúltimo), junto a su partícula si la lleva. No es infalible (apodos, nombres compuestos).
 */
export function apellido(jugador: string): string {
  const palabras = jugador.trim().split(/\s+/)
  if (palabras.length <= 2) return palabras[palabras.length - 1] ?? ''
  const penultima = palabras[palabras.length - 2]!
  if (PARTICULAS.has(penultima.toLowerCase())) return palabras.slice(-2).join(' ')
  return penultima
}
