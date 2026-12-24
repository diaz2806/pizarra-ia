/** Rejilla de densidad de las acciones de un jugador sobre el campo (120 × 80). */
export interface Densidad {
  columnas: number
  filas: number
  /** Valor suavizado de cada celda, fila a fila (índice = fila * columnas + columna). */
  valores: number[]
  /** El mayor valor de la rejilla (0 si no hay acciones). */
  maximo: number
}

export const ANCHO_CAMPO = 120
export const ALTO_CAMPO = 80

/**
 * Cuenta las acciones en una rejilla de `columnas × filas` celdas y la suaviza: cada acción
 * suma un núcleo gaussiano (desviación `sigma`, en celdas) centrado en su posición.
 * Con una sola acción, la celda más caliente es la que la contiene.
 */
export function densidad(
  acciones: readonly { x: number; y: number }[],
  columnas = 24,
  filas = 16,
  sigma = 1.4,
): Densidad {
  const valores = new Array<number>(columnas * filas).fill(0)
  const radio = Math.ceil(sigma * 3)
  for (const { x, y } of acciones) {
    // Posición de la acción en unidades de celda (continua), acotada al campo.
    const cx = Math.min(Math.max(x / ANCHO_CAMPO, 0), 1) * columnas
    const cy = Math.min(Math.max(y / ALTO_CAMPO, 0), 1) * filas
    const col0 = Math.min(Math.floor(cx), columnas - 1)
    const fila0 = Math.min(Math.floor(cy), filas - 1)
    for (let fila = Math.max(0, fila0 - radio); fila <= Math.min(filas - 1, fila0 + radio); fila++) {
      for (let col = Math.max(0, col0 - radio); col <= Math.min(columnas - 1, col0 + radio); col++) {
        const d2 = (col + 0.5 - cx) ** 2 + (fila + 0.5 - cy) ** 2
        valores[fila * columnas + col]! += Math.exp(-d2 / (2 * sigma * sigma))
      }
    }
  }
  return { columnas, filas, valores, maximo: valores.reduce((m, v) => Math.max(m, v), 0) }
}

/** Índice de la celda más caliente (la primera si hay empate), o -1 si no hay acciones. */
export function celdaMasCaliente(d: Densidad): number {
  return d.maximo > 0 ? d.valores.indexOf(d.maximo) : -1
}
