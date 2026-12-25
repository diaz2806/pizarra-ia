import { useCallback, useEffect, useState } from 'react'

import { NoEncontrado, SinConexion } from './api/errores'

type Estado<T> = { datos?: T; error?: string; noEncontrado?: boolean; sinConexion?: boolean }
type Resultado<T> = Estado<T> & { reintentar: () => void }

/**
 * Lee de la API cada vez que cambia `clave`. `reintentar` vuelve a pedir los datos
 * (un contador de intentos relanza el efecto); mientras llegan, no hay datos ni error.
 */
export function useConsulta<T>(pedir: () => Promise<T>, clave: string | number): Resultado<T> {
  const [estado, setEstado] = useState<Estado<T> & { clave?: string | number; intento?: number }>({})
  const [intento, setIntento] = useState(0)
  const reintentar = useCallback(() => setIntento((n) => n + 1), [])

  useEffect(() => {
    let vigente = true
    pedir().then(
      (datos) => vigente && setEstado({ clave, intento, datos }),
      (error: unknown) =>
        vigente &&
        setEstado({
          clave,
          intento,
          error: error instanceof Error ? error.message : 'Error',
          noEncontrado: error instanceof NoEncontrado,
          sinConexion: error instanceof SinConexion,
        }),
    )
    return () => {
      vigente = false
    }
    // `pedir` es una función nueva en cada render: mandan `clave` e `intento`.
  }, [clave, intento])

  // No enseñar lo de la clave anterior ni lo del intento anterior mientras llega lo nuevo.
  // `Object.is`: la clave de `/partido/abc` es `NaN` y debe llegar a enseñar su error.
  const vigente = Object.is(estado.clave, clave) && estado.intento === intento
  return {
    ...(vigente
      ? {
          datos: estado.datos,
          error: estado.error,
          noEncontrado: estado.noEncontrado,
          sinConexion: estado.sinConexion,
        }
      : {}),
    reintentar,
  }
}
