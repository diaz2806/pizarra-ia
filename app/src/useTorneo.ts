import {
  createContext,
  createElement,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { useSearchParams } from 'react-router-dom'

import { EURO_2024, TORNEOS, torneoDeOrigen, type Torneo } from './torneos'

type Origen = Torneo['origen']

/**
 * El torneo que fija la página que se ve (el del partido abierto), si lo fija: manda sobre
 * `?torneo=` para que la cabecera y los enlaces no lo pierdan al entrar en un partido sin el
 * parámetro. Sin página que lo fije, `null`.
 */
const TorneoDePagina = createContext<{ origen: Origen | null; fijar: (origen: Origen | null) => void }>({
  origen: null,
  fijar: () => {},
})

/** Envuelve la app (cabecera incluida) para que las páginas puedan fijar su torneo. */
export function ProveedorTorneo({ children }: { children: ReactNode }) {
  const [origen, fijar] = useState<Origen | null>(null)
  const valor = useMemo(() => ({ origen, fijar }), [origen])
  return createElement(TorneoDePagina.Provider, { value: valor }, children)
}

/**
 * La página dice de qué torneo es (p. ej. `partido.origen`). Un origen que no es un torneo
 * (`subido`, `directo`) o que aún no se sabe no fija nada. Se suelta al salir de la página.
 */
export function useFijarTorneo(origen: string | null | undefined) {
  const { fijar } = useContext(TorneoDePagina)
  const valido = TORNEOS.find((torneo) => torneo.origen === origen)?.origen ?? null
  useEffect(() => {
    if (!valido) return
    fijar(valido)
    return () => fijar(null)
  }, [fijar, valido])
}

/** Añade `?torneo=` a una ruta si el torneo no es el de por defecto (la Euro). */
export function rutaConTorneo(ruta: string, torneo: Torneo): string {
  if (torneo.origen === EURO_2024.origen) return ruta
  return `${ruta}${ruta.includes('?') ? '&' : '?'}torneo=${torneo.origen}`
}

/**
 * El torneo elegido, guardado en la URL (`?torneo=`, ADR 0016). Sin parámetro, o con uno
 * desconocido, es la Euro; si la página fija el suyo (`useFijarTorneo`), manda el de la página.
 * `enlace` escribe una ruta que mantiene el torneo al navegar.
 */
export function useTorneo() {
  const [parametros, fijarParametros] = useSearchParams()
  const deLaPagina = useContext(TorneoDePagina).origen
  const torneo = torneoDeOrigen(deLaPagina ?? parametros.get('torneo'))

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
