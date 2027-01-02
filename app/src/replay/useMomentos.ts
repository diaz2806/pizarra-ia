/** La cola de tarjetas y cambios del replay (ver `momentos.ts`), con la del gol. */
import { useEffect, useState } from 'react'

import { activar, entrar, terminar, type EstadoGoles } from './gol'
import { DURA_MOMENTO, type Momento } from './momentos'

/** Con esta marca en `sessionStorage` el momento se queda en pantalla (la usa `captura.mjs`). */
export const MARCA_CONGELAR_MOMENTO = 'pizarra:congela-momento'

const reducido = () =>
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

const congelado = () => {
  try {
    return window.sessionStorage.getItem(MARCA_CONGELAR_MOMENTO) !== null
  } catch {
    return false
  }
}

/** La cola de momentos del replay: devuelve el que se enseña ahora (o `undefined`). */
export function useMomentos(
  momentos: Momento[],
  { t, ventana, salto }: { t: number; ventana: number; salto: number },
): Momento | undefined {
  const [estado, setEstado] = useState<EstadoGoles<Momento>>({ vistos: 0, espera: [], salto })
  const saltado = salto !== estado.salto
  let efectivo = entrar(estado, momentos, { t, ventana, saltado, reducido: reducido() })
  if (saltado) efectivo = { ...efectivo, salto }
  efectivo = activar(efectivo)
  if (efectivo !== estado) setEstado(efectivo)

  const activo = efectivo.activo?.gol.n
  useEffect(() => {
    if (activo === undefined) return
    let id = setTimeout(function intento() {
      if (congelado()) id = setTimeout(intento, 100)
      else setEstado(terminar)
    }, DURA_MOMENTO)
    return () => clearTimeout(id)
  }, [activo])

  // Si el cartel ganó una fila (doble cambio), se enseña la versión al día.
  const enPantalla = efectivo.activo?.gol
  return enPantalla && (momentos.find((m) => m.n === enPantalla.n) ?? enPantalla)
}
