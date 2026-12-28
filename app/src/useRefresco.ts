import { useEffect, useRef } from 'react'

/** Cada cuánto se vuelve a mirar lo que está en directo (cabecera y `/directo`). */
export const REFRESCO_DIRECTO_MS = 60_000

/**
 * Llama a `refrescar` cada `cadaMs` mientras la pestaña esté a la vista (si `document.hidden`,
 * se salta esa vuelta). Con `activo` en `false` no hace nada. El intervalo se limpia al desmontar.
 */
export function useRefresco(refrescar: () => void, activo: boolean, cadaMs = REFRESCO_DIRECTO_MS) {
  // La última función, sin relanzar el intervalo en cada render.
  const ultima = useRef(refrescar)
  ultima.current = refrescar
  useEffect(() => {
    if (!activo) return
    const intervalo = window.setInterval(() => {
      if (!document.hidden) ultima.current()
    }, cadaMs)
    return () => window.clearInterval(intervalo)
  }, [activo, cadaMs])
}
