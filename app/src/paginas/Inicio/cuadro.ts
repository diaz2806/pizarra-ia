import type { Partido } from '../../api'

export const RONDAS = [
  { fase: 'Round of 16', titulo: 'Octavos de final' },
  { fase: 'Quarter-finals', titulo: 'Cuartos de final' },
  { fase: 'Semi-finals', titulo: 'Semifinales' },
  { fase: 'Final', titulo: 'Final' },
] as const

export interface Cruce {
  partido: Partido
  /** Selección que pasó (o campeona); `undefined` si los datos no lo dicen. */
  ganadora?: string
}

const juega = (partido: Partido, seleccion: string) =>
  partido.local === seleccion || partido.visitante === seleccion

/**
 * Rondas del cuadro, ordenadas para que cada cruce quede junto al que sale de él.
 * Quien pasa tras empatar (penaltis) se sabe por la ronda siguiente.
 */
export function montarCuadro(partidos: Partido[]): Cruce[][] {
  const rondas = RONDAS.map(({ fase }) => partidos.filter((partido) => partido.fase === fase))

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
