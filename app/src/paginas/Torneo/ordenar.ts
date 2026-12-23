/** Ordenar la tabla del torneo: lo único que el front hace con las cifras (T1002). */

export type Direccion = 'asc' | 'desc'

export const invertir = (direccion: Direccion): Direccion => (direccion === 'asc' ? 'desc' : 'asc')

/**
 * Copia de `filas` ordenada por `valor`. Lo que no tiene valor (`null`) va siempre al final,
 * sea cual sea la dirección: una selección que no ha jugado no debe encabezar ninguna columna.
 * Los empates quedan por `desempate` (el nombre), así el orden es estable y predecible.
 */
export function ordenar<T>(
  filas: readonly T[],
  valor: (fila: T) => number | string | null,
  direccion: Direccion,
  desempate: (fila: T) => string,
): T[] {
  const signo = direccion === 'asc' ? 1 : -1
  return [...filas].sort((a, b) => {
    const x = valor(a)
    const y = valor(b)
    if (x === null || y === null) {
      if (x !== y) return x === null ? 1 : -1
    } else if (x !== y) {
      const orden = typeof x === 'string' ? x.localeCompare(String(y), 'es') : x - (y as number)
      if (orden !== 0) return signo * orden
    }
    return desempate(a).localeCompare(desempate(b), 'es')
  })
}
