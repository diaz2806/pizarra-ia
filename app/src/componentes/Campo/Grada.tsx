import type { CSSProperties } from 'react'

import estilos from './Campo.module.css'

/**
 * La grada del fondo en la vista estadio: la afición de cada selección en su mitad, con su
 * color, y las vallas LED. Con `estalla` (un gol) la grada salta y se ilumina, y las vallas
 * se encienden en el color de quien marca.
 * Decoración pura: sin datos y fuera del árbol de accesibilidad.
 */
export default function Grada({
  colores,
  estalla,
  colorGol,
}: {
  colores: [string, string]
  estalla: boolean
  colorGol?: string
}) {
  const estilo = {
    '--aficion-local': colores[0],
    '--aficion-visitante': colores[1],
    '--color-gol': colorGol ?? 'var(--amarilla)',
  } as CSSProperties
  return (
    <div className={`${estilos.grada} ${estalla ? estilos.estalla : ''}`} style={estilo} aria-hidden="true">
      <div className={estilos.cielo} />
      <div className={estilos.publico}>
        <div className={estilos.aficion} data-lado="local" />
        <div className={estilos.aficion} data-lado="visitante" />
      </div>
      <div className={estilos.vallas} />
    </div>
  )
}
