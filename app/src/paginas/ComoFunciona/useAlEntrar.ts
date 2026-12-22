import { useEffect, useRef, useState } from 'react'

/** ¿La persona pide menos movimiento? */
export const sinMovimiento = () =>
  typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/**
 * Marca un bloque como visible la primera vez que entra en pantalla (`IntersectionObserver`).
 * Con `prefers-reduced-motion`, o sin `IntersectionObserver`, está visible desde el principio:
 * todo aparece quieto y en su estado final.
 */
export function useAlEntrar<T extends Element>() {
  const ref = useRef<T>(null)
  const [visible, setVisible] = useState(() => typeof IntersectionObserver === 'undefined' || sinMovimiento())

  useEffect(() => {
    const elemento = ref.current
    if (visible || !elemento) return
    const observador = new IntersectionObserver(
      (entradas) => {
        if (entradas.some((entrada) => entrada.isIntersecting)) {
          setVisible(true)
          observador.disconnect()
        }
      },
      { threshold: 0.25 },
    )
    observador.observe(elemento)
    return () => observador.disconnect()
  }, [visible])

  return [ref, visible] as const
}
