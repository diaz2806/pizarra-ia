/** Duración del recuento de las cifras grandes (T2003). */
export const DURACION_MS = 600

// Cifras que se cuentan: un número entero o con coma decimal, con un apóstrofo opcional
// («90'», «0,45», «12»). Todo lo demás («5 de 7», «—») se enseña tal cual.
const CONTABLE = /^(\d+)(?:,(\d+))?(')?$/

/** ¿Es una cifra que se puede contar desde 0? */
export function esContable(valor: string): boolean {
  return CONTABLE.test(valor)
}

/**
 * El texto que se enseña en el instante `t` (0 a DURACION_MS) del recuento de `valor`.
 * Con `t >= DURACION_MS` devuelve `valor` tal cual, con sus mismos decimales.
 */
export function fotograma(valor: string, t: number): string {
  const m = CONTABLE.exec(valor)
  if (!m || t >= DURACION_MS) return valor
  const decimales = m[2]?.length ?? 0
  const final = Number(`${m[1]}.${m[2] ?? '0'}`)
  const avance = Math.max(0, t) / DURACION_MS
  const suave = 1 - (1 - avance) ** 3
  const texto = (final * suave).toFixed(decimales).replace('.', ',')
  return `${texto}${m[3] ?? ''}`
}
