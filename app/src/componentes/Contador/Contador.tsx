import { useEffect, useState } from 'react'

import { DURACION_MS, esContable, fotograma } from './contar'

const sinMovimiento = () =>
  typeof window === 'undefined' || !window.matchMedia || window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Una cifra que cuenta desde 0 hasta `valor` en 600 ms. Acaba siempre en el texto exacto de `valor`. */
export default function Contador({ valor }: { valor: string }) {
  const contar = esContable(valor) && !sinMovimiento()
  const [texto, setTexto] = useState(contar ? fotograma(valor, 0) : valor)

  useEffect(() => {
    if (!contar) {
      setTexto(valor)
      return
    }
    let marco = 0
    const inicio = performance.now()
    const paso = (ahora: number) => {
      const t = ahora - inicio
      setTexto(fotograma(valor, t))
      if (t < DURACION_MS) marco = requestAnimationFrame(paso)
    }
    marco = requestAnimationFrame(paso)
    return () => cancelAnimationFrame(marco)
  }, [valor, contar])

  return (
    <span data-contando={texto !== valor ? '' : undefined}>{texto}</span>
  )
}
