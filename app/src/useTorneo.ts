import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

import { EURO_2024, torneoDeOrigen, type Torneo } from './torneos'

/** Añade `?torneo=` a una ruta si el torneo no es el de por defecto (la Euro). */
export function rutaConTorneo(ruta: string, torneo: Torneo): string {
  if (torneo.origen === EURO_2024.origen) return ruta
  return `${ruta}${ruta.includes('?') ? '&' : '?'}torneo=${torneo.origen}`
}

/**
 * El torneo elegido, guardado en la URL (`?torneo=`, ADR 0016). Sin parámetro, o con uno
 * desconocido, es la Euro. `enlace` escribe una ruta que mantiene el torneo al navegar.
 */
export function useTorneo() {
  const [parametros, fijarParametros] = useSearchParams()
  const torneo = torneoDeOrigen(parametros.get('torneo'))

  const elegir = useCallback(
    (origen: Torneo['origen']) => {
      fijarParametros(
        (actuales) => {
          const nuevos = new URLSearchParams(actuales)
          if (origen === EURO_2024.origen) nuevos.delete('torneo')
          else nuevos.set('torneo', origen)
          return nuevos
        },
        { replace: true },
      )
    },
    [fijarParametros],
  )

  const enlace = useCallback((ruta: string) => rutaConTorneo(ruta, torneo), [torneo])

  return { torneo, elegir, enlace }
}
