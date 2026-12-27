import type { Partido } from '../../api'
import type { Ronda } from '../../torneos'

export interface Cruce {
  partido: Partido
  /** Selección que pasó (o campeona); `undefined` si los datos no lo dicen. */
  ganadora?: string
}

const juega = (partido: Partido, seleccion: string) =>
  partido.local === seleccion || partido.visitante === seleccion

/**
 * Rondas del cuadro, ordenadas para que cada cruce quede junto al que sale de él.
 * Quien pasa tras empatar (penaltis) se sabe por la ronda siguiente. `rondasDelTorneo`
 * son `Torneo.rondas` (distintas en cada torneo); el partido por el tercer puesto no entra.
 * Se importa solo el tipo de `torneos`: el test de Node lee este fichero sin resolver `.ts`.
 */
export function montarCuadro(partidos: Partido[], rondasDelTorneo: readonly Ronda[]): Cruce[][] {
  const rondas = rondasDelTorneo.map(({ fase }) => partidos.filter((partido) => partido.fase === fase))

  for (let i = rondas.length - 2; i >= 0; i--) {
    const anteriores = rondas[i]!
    const ordenados = rondas[i + 1]!
      .flatMap((siguiente) => [siguiente.local, siguiente.visitante])
      .flatMap((seleccion) => anteriores.find((partido) => juega(partido, seleccion)) ?? [])
    rondas[i] = [...ordenados, ...anteriores.filter((partido) => !ordenados.includes(partido))]
  }

  return rondas.map((ronda, i) =>
    ronda.map((partido) => {
      const { local, visitante, goles_local, goles_visitante } = partido
      let ganadora: string | undefined
      if (goles_local !== goles_visitante) {
        ganadora = goles_local > goles_visitante ? local : visitante
      } else {
        ganadora = [local, visitante].find((seleccion) =>
          rondas[i + 1]?.some((siguiente) => juega(siguiente, seleccion)),
        )
      }
      return { partido, ganadora }
    }),
  )
}

/** Selección campeona: la que gana la final (`undefined` si aún no hay final o no se sabe). */
export function campeona(cuadro: Cruce[][]): string | undefined {
  return cuadro[cuadro.length - 1]?.[0]?.ganadora
}

/**
 * Partidos de una selección en el cuadro, desde la primera ronda hasta la ronda `hastaRonda`
 * (índice del cuadro; por defecto, la final). Devuelve sus ids.
 */
export function caminoDe(
  cuadro: Cruce[][],
  seleccion: string,
  hastaRonda = cuadro.length - 1,
): Set<number> {
  const ids = new Set<number>()
  cuadro.slice(0, hastaRonda + 1).forEach((ronda) =>
    ronda.forEach(({ partido }) => {
      if (juega(partido, seleccion)) ids.add(partido.id)
    }),
  )
  return ids
}

/**
 * Cruces que se iluminan al pasar por un partido: el camino de sus dos selecciones
 * hasta la ronda de ese partido, incluido él.
 */
export function caminoHasta(cuadro: Cruce[][], idPartido: number): Set<number> {
  const ronda = cuadro.findIndex((cruces) => cruces.some(({ partido }) => partido.id === idPartido))
  const partido = cuadro[ronda]?.find((cruce) => cruce.partido.id === idPartido)?.partido
  if (!partido) return new Set()
  return new Set([
    ...caminoDe(cuadro, partido.local, ronda),
    ...caminoDe(cuadro, partido.visitante, ronda),
  ])
}

export interface Goleador {
  seleccion: string
  jugador: string
  apodo: string | null
  minuto: number
  /** Para escribir el minuto como el marcador (`minutoDeJuego`): «47'», «45+2'». */
  periodo: number
}

interface TiroMinimo {
  seleccion: string
  jugador: string | null
  apodo?: string | null
  minuto: number
  es_gol: boolean
  periodo: number
}

/** Goles de los tiros, por minuto. Se descarta el periodo 5 (tanda de penaltis) por si llegara. */
export function goleadores(tiros: TiroMinimo[]): Goleador[] {
  return tiros
    .filter((tiro) => tiro.es_gol && tiro.periodo < 5)
    .sort((a, b) => a.minuto - b.minuto)
    .map(({ seleccion, jugador, apodo, minuto, periodo }) => ({
      seleccion,
      jugador: jugador ?? 'Sin nombre',
      apodo: apodo ?? null,
      minuto,
      periodo,
    }))
}
