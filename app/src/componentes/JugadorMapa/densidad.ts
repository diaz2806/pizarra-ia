/** Medidas del campo en las coordenadas de StatsBomb que llegan al mapa. */
export const ANCHO_CAMPO = 120
export const ALTO_CAMPO = 80

/** Rejilla de 24 × 16 celdas (de 5 × 5 unidades). */
export const COLUMNAS = 24
export const FILAS = 16

/** Desviación típica del suavizado, en celdas. */
export const SUAVIZADO = 1.2

export interface Punto {
  x: number
  y: number
}

export interface Densidad {
  columnas: number
  filas: number
  /** Por filas (`fila * columnas + columna`), de 0 a 1; 1 es la celda más caliente. */
  valores: number[]
}

/**
 * Densidad de acciones sobre el campo: cada acción suma una campana gaussiana centrada en su
 * posición, evaluada en el centro de cada celda, y el resultado se normaliza al máximo.
 * Sin acciones, todo es 0. Los puntos fuera del campo se ajustan a su borde.
 */
export function densidad(
  puntos: readonly Punto[],
  columnas = COLUMNAS,
  filas = FILAS,
  suavizado = SUAVIZADO,
): Densidad {
  const valores = new Array<number>(columnas * filas).fill(0)
  for (const p of puntos) {
    // Posición de la acción en unidades de celda.
    const cx = (Math.min(Math.max(p.x, 0), ANCHO_CAMPO) / ANCHO_CAMPO) * columnas
    const cy = (Math.min(Math.max(p.y, 0), ALTO_CAMPO) / ALTO_CAMPO) * filas
    for (let f = 0; f < filas; f++) {
      for (let c = 0; c < columnas; c++) {
        const dx = c + 0.5 - cx
        const dy = f + 0.5 - cy
        valores[f * columnas + c]! += Math.exp(-(dx * dx + dy * dy) / (2 * suavizado * suavizado))
      }
    }
  }
  const maximo = Math.max(0, ...valores)
  return { columnas, filas, valores: maximo > 0 ? valores.map((v) => v / maximo) : valores }
}
