/**
 * Los otros momentos del partido que la tele enseña: las tarjetas y los cambios. Cuando el
 * replay pasa por uno, El campo lo canta ~2,6 s (la tarjeta que sale del bolsillo del
 * árbitro, el cartel luminoso del cuarto árbitro). Usa la misma cola que el gol: uno detrás
 * de otro, nada al saltar y nada si el sistema pide menos movimiento. La cola, en
 * `useMomentos.ts`; aquí, lo puro (se prueba en `scripts/momentos-test.mjs`).
 */
import type { Jugada } from './useReplay'

/** Lo que dura cada momento en pantalla, en milisegundos reales. */
export const DURA_MOMENTO = 2600
/** Cambios de la misma selección separados por menos de esto (segundos de juego) van en un cartel. */
export const MISMO_CAMBIO = 30

export type Tarjeta = 'amarilla' | 'segunda' | 'roja'

const TARJETAS: Record<string, Tarjeta> = {
  'Yellow Card': 'amarilla',
  'Second Yellow': 'segunda',
  'Red Card': 'roja',
}

export type Momento =
  | { clase: 'tarjeta'; n: number; t: number; jugada: Jugada; tarjeta: Tarjeta }
  | { clase: 'cambio'; n: number; t: number; jugada: Jugada; cambios: { sale: string; entra: string | null }[] }

/** La tarjeta que enseña el árbitro en esta jugada, si la hay. */
export function tarjetaDe(jugada: Pick<Jugada, 'tipo' | 'resultado'>): Tarjeta | undefined {
  if (jugada.tipo !== 'Foul Committed' && jugada.tipo !== 'Bad Behaviour') return undefined
  return TARJETAS[jugada.resultado ?? '']
}

/**
 * Añade la jugada a `momentos` si es una tarjeta o un cambio. Un cambio de la misma
 * selección pocos segundos después del anterior entra en su mismo cartel (el doble cambio).
 */
export function anotar(momentos: Momento[], jugada: Jugada): void {
  const tarjeta = tarjetaDe(jugada)
  if (tarjeta) {
    momentos.push({ clase: 'tarjeta', n: jugada.n, t: jugada.t, jugada, tarjeta })
    return
  }
  if (jugada.tipo !== 'Substitution' || !jugada.jugador) return
  const cambio = { sale: jugada.jugador, entra: jugada.entra ?? null }
  const ultimo = momentos[momentos.length - 1]
  if (
    ultimo?.clase === 'cambio' &&
    ultimo.jugada.seleccion === jugada.seleccion &&
    ultimo.jugada.periodo === jugada.periodo &&
    jugada.t - ultimo.t <= MISMO_CAMBIO
  ) {
    // Un objeto nuevo: quien ya lo esté enseñando vuelve a pintarse con la fila añadida.
    momentos[momentos.length - 1] = { ...ultimo, cambios: [...ultimo.cambios, cambio] }
    return
  }
  momentos.push({ clase: 'cambio', n: jugada.n, t: jugada.t, jugada, cambios: [cambio] })
}
