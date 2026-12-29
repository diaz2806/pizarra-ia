import { useCallback, useEffect, useRef, useState } from 'react'

import { api, type FotogramaSeguimiento, type Seguimiento } from '../../api'

/** Segundos de cada petición: unos 300 fotogramas, a 5 por segundo. */
export const VENTANA = 60

export interface DatosSeguimiento {
  jugadores: Seguimiento['jugadores']
  periodos: Seguimiento['periodos']
  /** Los fotogramas de la ventana `k` del periodo, si ya han llegado (y la pide si no). */
  fotogramas: (periodo: number, k: number) => FotogramaSeguimiento[] | undefined
}

/**
 * El seguimiento de los 22 (ADR 0020), por ventanas de `VENTANA` segundos que se piden al
 * necesitarlas. `null` mientras se sabe si el partido lo tiene y si no lo tiene.
 */
export function useSeguimiento(id: number, activo = true): DatosSeguimiento | null {
  const [meta, setMeta] = useState<Pick<Seguimiento, 'jugadores' | 'periodos'> | null>(null)
  const ventanas = useRef(new Map<string, FotogramaSeguimiento[]>())
  const pedidas = useRef(new Set<string>())

  useEffect(() => {
    setMeta(null)
    ventanas.current = new Map()
    pedidas.current = new Set()
    if (!activo) return
    let vivo = true
    api.seguimiento(id, 1, 0, 0).then(
      (respuesta) => {
        if (!vivo || !respuesta) return
        const { jugadores, periodos } = respuesta.datos
        if (Object.keys(periodos).length) setMeta({ jugadores, periodos })
      },
      () => undefined,
    )
    return () => {
      vivo = false
    }
  }, [id, activo])

  const fotogramas = useCallback(
    (periodo: number, k: number) => {
      const clave = `${periodo}:${k}`
      const lista = ventanas.current.get(clave)
      if (lista || pedidas.current.has(clave) || k < 0) return lista
      pedidas.current.add(clave)
      api.seguimiento(id, periodo, k * VENTANA, (k + 1) * VENTANA).then(
        (respuesta) => ventanas.current.set(clave, respuesta?.datos.fotogramas ?? []),
        // Un fallo se puede reintentar en el siguiente fotograma.
        () => pedidas.current.delete(clave),
      )
      return undefined
    },
    [id],
  )

  return meta ? { ...meta, fotogramas } : null
}

/** Los dos fotogramas que rodean `t` (por la izquierda, el último con `t` menor o igual). */
export function alrededor(lista: FotogramaSeguimiento[], t: number): [FotogramaSeguimiento, FotogramaSeguimiento] | undefined {
  if (!lista.length) return undefined
  let [bajo, alto] = [0, lista.length]
  while (bajo < alto) {
    const medio = (bajo + alto) >> 1
    if (lista[medio]!.t <= t) bajo = medio + 1
    else alto = medio
  }
  const antes = lista[Math.max(bajo - 1, 0)]!
  const despues = lista[Math.min(bajo, lista.length - 1)]!
  return [antes, despues]
}

/** De `a` a `b` según `t`: una mezcla lineal, sin pasarse de ninguno de los dos. */
export function mezcla(a: number, b: number, ta: number, tb: number, t: number): number {
  if (tb <= ta) return a
  const f = Math.min(Math.max((t - ta) / (tb - ta), 0), 1)
  return a + (b - a) * f
}
