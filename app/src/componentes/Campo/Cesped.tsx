import { useId } from 'react'

import estilos from './Campo.module.css'
import { franja } from './franja'

const FRANJAS = Array.from({ length: 12 }, (_, i) => i)

/**
 * El terreno de juego en las coordenadas de StatsBomb: 120 × 80, como una noche de final:
 * franjas de corte, la textura de la hierba, la luz de los cuatro focos, porterías con su red
 * y todas las marcas (puntos de penalti, arcos de córner). Con `apagado` las franjas pierden
 * el verde y no hay luz ni textura, para que una escala encima se lea limpia.
 */
export default function Cesped({ apagado = false }: { apagado?: boolean }) {
  const id = useId().replace(/:/g, '')
  return (
    <g aria-hidden="true">
      {!apagado && (
        <defs>
          {/* La hierba: un grano fino que solo se nota de cerca. */}
          <filter id={`${id}grano`} x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="1.6 0.9" numOctaves="2" seed="7" result="ruido" />
            <feColorMatrix
              in="ruido"
              type="matrix"
              values="0 0 0 0 0.05  0 0 0 0 0.12  0 0 0 0 0.06  0 0 0 0.55 -0.18"
            />
          </filter>
          {/* Los focos: luz desde las cuatro esquinas y el centro algo más oscuro. */}
          <radialGradient id={`${id}foco`} cx="50%" cy="50%" r="50%">
            <stop offset="0" stopColor="#fff" stopOpacity="0.16" />
            <stop offset="1" stopColor="#fff" stopOpacity="0" />
          </radialGradient>
          <radialGradient id={`${id}vineta`} cx="50%" cy="50%" r="72%">
            <stop offset="0.55" stopColor="#000" stopOpacity="0" />
            <stop offset="1" stopColor="#000" stopOpacity="0.38" />
          </radialGradient>
          <pattern id={`${id}red`} width="0.8" height="0.8" patternUnits="userSpaceOnUse">
            <path d="M0 0L0.8 0.8M0.8 0L0 0.8" stroke="var(--cal)" strokeWidth="0.08" strokeOpacity="0.55" />
          </pattern>
        </defs>
      )}
      {FRANJAS.map((i) => (
        <rect key={i} x={i * 10} width={10} height={80} {...franja(i, apagado)} />
      ))}
      {!apagado && (
        <g className={estilos.luzCampo}>
          <rect width={120} height={80} filter={`url(#${id}grano)`} />
          {[
            [0, 0],
            [120, 0],
            [0, 80],
            [120, 80],
          ].map(([cx, cy]) => (
            <ellipse key={`${cx}-${cy}`} cx={cx} cy={cy} rx={62} ry={46} fill={`url(#${id}foco)`} />
          ))}
          <rect width={120} height={80} fill={`url(#${id}vineta)`} />
        </g>
      )}
      <g className={estilos.cal}>
        <rect x={0.5} y={0.5} width={119} height={79} />
        <line x1={60} y1={0.5} x2={60} y2={79.5} />
        <circle cx={60} cy={40} r={10} />
        <rect x={0.5} y={18} width={17.5} height={44} />
        <rect x={0.5} y={30} width={5.5} height={20} />
        <rect x={102} y={18} width={17.5} height={44} />
        <rect x={114} y={30} width={5.5} height={20} />
        <path d="M18 32a10 10 0 0 1 0 16M102 32a10 10 0 0 0 0 16" />
        {/* Arcos de córner. */}
        <path d="M0.5 1.6a1.1 1.1 0 0 0 1.1 -1.1M118.4 0.5a1.1 1.1 0 0 0 1.1 1.1M0.5 78.4a1.1 1.1 0 0 1 1.1 1.1M118.4 79.5a1.1 1.1 0 0 1 1.1 -1.1" />
      </g>
      <g className={estilos.puntos}>
        <circle cx={60} cy={40} r={0.45} />
        <circle cx={12} cy={40} r={0.4} />
        <circle cx={108} cy={40} r={0.4} />
      </g>
      {!apagado && (
        <g className={estilos.porterias}>
          {/* Porterías: la red y los palos, pegadas a la línea (el campo se dibuja sin margen). */}
          <rect x={0.5} y={36} width={1.6} height={8} fill={`url(#${id}red)`} />
          <rect x={117.9} y={36} width={1.6} height={8} fill={`url(#${id}red)`} />
          <path d="M0.5 36H2.1V44H0.5M119.5 36H117.9V44H119.5" />
        </g>
      )}
    </g>
  )
}
