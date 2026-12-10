import { useEffect, useState } from 'react'

type Estado<T> = { datos?: T; error?: string }

/** Lee de la API cada vez que cambia `clave`. */
export function useConsulta<T>(pedir: () => Promise<T>, clave: string | number): Estado<T> {
  const [estado, setEstado] = useState<Estado<T> & { clave?: string | number }>({})

  useEffect(() => {
    let vigente = true
    pedir().then(
      (datos) => vigente && setEstado({ clave, datos }),
      (error: unknown) =>
        vigente && setEstado({ clave, error: error instanceof Error ? error.message : 'Error' }),
    )
    return () => {
      vigente = false
    }
    // `pedir` es una función nueva en cada render: manda `clave`.
  }, [clave])

  // No enseñar lo de la clave anterior mientras llega lo nuevo.
  return estado.clave === clave ? estado : {}
}
