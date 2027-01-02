import type { CSSProperties } from 'react'

import estilos from './Campo.module.css'

/** Flashes de la grada: posición (en % de la grada), retraso y ritmo, repartidos sin agruparse. */
const FLASHES = Array.from({ length: 36 }, (_, i) => ({
  x: (i * 61.8) % 100,
  y: 18 + ((i * 37) % 62),
  retraso: ((i * 0.73) % 4).toFixed(2),
  ritmo: (2.6 + ((i * 0.41) % 2.4)).toFixed(2),
}))

/**
 * La grada del fondo en la vista estadio: la afición de cada selección en su mitad, los flashes
 * de los móviles, las torres de los focos y las vallas LED. Con `estalla` (un gol) la grada
 * salta, los flashes se disparan y las vallas se encienden en el color de quien marca.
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
      <div className={estilos.torre} data-lado="izquierda" />
      <div className={estilos.torre} data-lado="derecha" />
      <div className={estilos.publico}>
        <div className={estilos.aficion} data-lado="local" />
        <div className={estilos.aficion} data-lado="visitante" />
        {FLASHES.map((f, i) => (
          <span
            key={i}
            className={estilos.flash}
            style={
              {
                left: `${f.x}%`,
                top: `${f.y}%`,
                animationDelay: `${f.retraso}s`,
                '--ritmo': `${f.ritmo}s`,
              } as CSSProperties
            }
          />
        ))}
      </div>
      <div className={estilos.vallas} />
    </div>
  )
}
