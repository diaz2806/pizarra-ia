import { useEffect, useState } from 'react'

import { hayMovimiento } from '../../movimiento'
import { DURACION_CUENTA, textoContando } from './contar'

/**
 * Una cifra grande que cuenta desde 0 hasta su valor al aparecer. Lectores de pantalla y
 * texto final: siempre el valor exacto; sin movimiento, se escribe de golpe.
 */
export default function Contador({ texto, className }: { texto: string; className?: string }) {
  const [progreso, setProgreso] = useState(() => (hayMovimiento() ? 0 : 1))

  useEffect(() => {
    if (!hayMovimiento()) {
      setProgreso(1)
      return
    }
    let marco = 0
    let inicio: number | null = null
    const paso = (ahora: number) => {
      inicio ??= ahora
      const t = Math.min(1, (ahora - inicio) / DURACION_CUENTA)
      setProgreso(t)
      if (t < 1) marco = requestAnimationFrame(paso)
    }
    setProgreso(0)
    marco = requestAnimationFrame(paso)
    return () => cancelAnimationFrame(marco)
  }, [texto])

  if (progreso >= 1) return <p className={className}>{texto}</p>
  return (
    <p className={className}>
      <span className="solo-lectores">{texto}</span>
      <span aria-hidden="true">{textoContando(texto, progreso)}</span>
    </p>
  )
}
