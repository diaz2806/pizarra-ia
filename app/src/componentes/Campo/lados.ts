/** Cada selección ataca hacia x = 120 en sus datos: la visitante se dibuja invertida. */
export interface Lados {
  local: string
  visitante: string
  colorDe: (seleccion: string) => string
  punto: (seleccion: string, x: number, y: number) => [number, number]
}

export function lados(local: string, visitante: string, colores: [string, string]): Lados {
  return {
    local,
    visitante,
    colorDe: (seleccion) => (seleccion === visitante ? colores[1] : colores[0]),
    punto: (seleccion, x, y) => (seleccion === visitante ? [120 - x, 80 - y] : [x, y]),
  }
}
