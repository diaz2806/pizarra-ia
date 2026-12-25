/**
 * Enlaces a un momento del replay (T903): la página del partido con `?minuto=73`.
 * Sin dependencias de la app para poder probarlo con Node (`scripts/enlace-test.mjs`).
 */

/** Minutos que acepta `?minuto=`: de la salida al final de la prórroga, con holgura de añadido. */
export const MINUTO_MAXIMO = 130

export interface Entorno {
  /** `location.origin`. */
  origin: string
  /** `import.meta.env.BASE_URL`: acaba en `/`. */
  base: string
  /** Modo estático: la ruta va tras el `#` (HashRouter). */
  estatico: boolean
}

function entornoActual(): Entorno {
  return {
    origin: location.origin,
    base: import.meta.env?.BASE_URL ?? '/',
    estatico: import.meta.env?.VITE_MODO === 'estatico',
  }
}

/** El minuto que se canta de una alerta (el 73' es el minuto 72 de los datos): `?minuto=73`. */
export const minutoDeEnlace = (alerta: { minuto: number }) => alerta.minuto + 1

/**
 * `?minuto=73`, y `&periodo=1` si se sabe la parte: el 46' de la primera (45+2') y el de
 * la segunda tienen el mismo minuto en los datos.
 */
export function consultaDelMomento(alerta: { minuto: number; periodo?: number | null }): string {
  const periodo = alerta.periodo ? `&periodo=${alerta.periodo}` : ''
  return `?minuto=${minutoDeEnlace(alerta)}${periodo}`
}

/** URL absoluta del partido abierto en el `minuto` que se canta. */
export function enlaceAlMomento(
  partidoId: number,
  alerta: { minuto: number; periodo?: number | null },
  entorno: Entorno = entornoActual(),
): string {
  const base = entorno.base.endsWith('/') ? entorno.base : `${entorno.base}/`
  const ruta = `partido/${partidoId}${consultaDelMomento(alerta)}`
  return `${entorno.origin}${base}${entorno.estatico ? '#/' : ''}${ruta}`
}

/** `?minuto=` como entero de 0 a 130; cualquier otra cosa (vacío, texto, 7.5, -3) se ignora. */
export function leerMinuto(valor: string | null): number | undefined {
  if (valor === null || !/^\d{1,3}$/.test(valor)) return undefined
  const minuto = Number(valor)
  return minuto <= MINUTO_MAXIMO ? minuto : undefined
}

/** `?periodo=` como entero de 1 a 4; cualquier otra cosa se ignora. */
export function leerPeriodo(valor: string | null): number | undefined {
  return valor !== null && /^[1-4]$/.test(valor) ? Number(valor) : undefined
}
