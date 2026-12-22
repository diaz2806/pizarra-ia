/**
 * Lógica de la comparación de dos jugadores (T1004), sin dependencias de la app para poder
 * probarla con Node (`scripts/comparar-test.mjs`). No calcula nada: ordena y escribe las cifras
 * que ya devuelve el endpoint de jugador.
 */
import type { JugadorEnPartido, NodoRed, XtDeJugador } from '../../api'

/** La ruta de la comparación: `a` a la izquierda, `b` a la derecha. */
export const rutaComparar = (partidoId: number, a: number, b: number) =>
  `/partido/${partidoId}/comparar/${a}/${b}`

export interface Candidato {
  jugador_id: number
  jugador: string
  dorsal: number | null
}

export interface GrupoCandidatos {
  seleccion: string
  jugadores: Candidato[]
}

/**
 * Los jugadores del partido para el selector, agrupados por selección (local primero) y sin
 * el propio jugador. Salen de la red de pases de cada selección, completada con el ranking de
 * xT: no hay un endpoint con la plantilla entera, así que un suplente sin pases ni xT no sale.
 */
export function agruparCandidatos(
  partido: { local: string; visitante: string },
  redes: Record<string, NodoRed[]>,
  xt: XtDeJugador[],
  excluir: number,
): GrupoCandidatos[] {
  return [partido.local, partido.visitante].map((seleccion) => {
    const porId = new Map<number, Candidato>()
    const anotar = (c: Candidato) => {
      if (c.jugador_id !== excluir && !porId.has(c.jugador_id)) porId.set(c.jugador_id, c)
    }
    for (const n of redes[seleccion] ?? []) anotar(n)
    for (const j of xt) if (j.seleccion === seleccion) anotar(j)
    const jugadores = [...porId.values()].map(({ jugador_id, jugador, dorsal }) => ({
      jugador_id,
      jugador,
      dorsal,
    }))
    // Por dorsal (sin dorsal, al final) y, si empatan, por nombre.
    jugadores.sort(
      (a, b) =>
        (a.dorsal ?? Infinity) - (b.dorsal ?? Infinity) || a.jugador.localeCompare(b.jugador, 'es'),
    )
    return { seleccion, jugadores }
  })
}

export interface FilaComparacion {
  nombre: string
  a: number | null
  b: number | null
  /** Decimales con los que se escribe la cifra. */
  decimales: number
}

/** Una cifra con coma decimal; si falta, «—» (nunca un cero inventado). */
export function escribirCifra(valor: number | null, decimales: number): string {
  return valor === null ? '—' : valor.toFixed(decimales).replace('.', ',')
}

/** Las mismas cifras que las tarjetas de la página de jugador, una fila por cifra. */
export function filasComparacion(a: JugadorEnPartido, b: JugadorEnPartido): FilaComparacion[] {
  const fila = (
    nombre: string,
    valor: (j: JugadorEnPartido) => number | null | undefined,
    decimales = 0,
  ): FilaComparacion => ({ nombre, a: valor(a) ?? null, b: valor(b) ?? null, decimales })
  return [
    fila('Minutos', (j) => j.minutos),
    fila('Pases completados', (j) => j.estadisticas?.pases_completados),
    fila('Tiros', (j) => j.estadisticas?.tiros),
    fila('xG', (j) => j.estadisticas?.xg, 2),
    fila('xT', (j) => j.xt?.xt, 2),
    fila('Recuperaciones', (j) => j.estadisticas?.recuperaciones),
    fila('Presiones', (j) => j.estadisticas?.presiones),
    fila('Faltas cometidas', (j) => j.estadisticas?.faltas_cometidas),
  ]
}
