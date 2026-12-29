/** Cómo se lee un evento del replay. */
import type { EventoReplay } from '../api'

/** La tanda de penaltis no cuenta para el marcador. */
export const TANDA = 5

/** Minuto en que termina cada periodo. */
const FIN_PERIODO: Record<number, number> = { 1: 45, 2: 90, 3: 105, 4: 120 }

export const esGol = (e: EventoReplay) =>
  (e.tipo === 'Shot' && e.resultado === 'Goal') || e.tipo === 'Own Goal For'

export const esTiro = (e: EventoReplay) => e.tipo === 'Shot' || e.tipo === 'Own Goal For'

export type Momento = Pick<EventoReplay, 'periodo' | 'minuto' | 'segundo'>

/** Como se canta en la tele: el segundo 0:30 es el 1' y, pasado el 45, «45+2'». */
export function minutoDeJuego({ periodo, minuto }: Momento): string {
  if (periodo === TANDA) return 'Penaltis'
  const fin = FIN_PERIODO[periodo] ?? 90
  return minuto >= fin ? `${fin}+${minuto - fin + 1}'` : `${minuto + 1}'`
}

/** Parte jugada del partido, de 0 a 1. El añadido no hace avanzar la barra. */
export function avance({ periodo, minuto, segundo }: Momento, prorroga: boolean): number {
  const fin = FIN_PERIODO[periodo] ?? 120
  return Math.min(minuto + segundo / 60, fin) / (prorroga ? 120 : 90)
}

/** Los tramos de 15 minutos (`pizarra.metricas.dominio.TRAMOS`): el descuento va con el último de su parte. */
const TRAMOS: Record<number, [string, number][]> = {
  1: [['0-15', 0], ['15-30', 15], ['30-45+', 30]],
  2: [['45-60', 45], ['60-75', 60], ['75-90+', 75]],
  3: [['90-105+', 90]],
  4: [['105-120+', 105]],
}

/** El tramo de un momento del partido; `undefined` en la tanda de penaltis. */
export function tramoDe({ periodo, minuto }: Pick<Momento, 'periodo' | 'minuto'>): string | undefined {
  const tramos = TRAMOS[periodo]
  if (!tramos) return undefined
  return [...tramos].reverse().find(([, inicio]) => minuto >= inicio)?.[0]
}
