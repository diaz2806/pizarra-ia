/** Relleno de cada franja del césped: con `apagado` (capa Amenaza) pasa a `--grada` al 60 %. */
export function franja(i: number, apagado: boolean): { fill: string; opacity?: number } {
  if (apagado) return { fill: 'var(--grada)', opacity: i % 2 ? 0.6 : 0.5 }
  return { fill: i % 2 ? 'var(--cesped-claro)' : 'var(--cesped)' }
}
