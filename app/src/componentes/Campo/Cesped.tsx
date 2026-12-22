import estilos from './Campo.module.css'
import { franja } from './franja'

const FRANJAS = Array.from({ length: 12 }, (_, i) => i)

/**
 * El terreno de juego en las coordenadas de StatsBomb: 120 × 80. Con `apagado` las franjas
 * pierden el verde para que una escala amarilla encima se lea limpia; las líneas siguen en `--cal`.
 */
export default function Cesped({ apagado = false }: { apagado?: boolean }) {
  return (
    <g aria-hidden="true">
      {FRANJAS.map((i) => (
        <rect
          key={i}
          x={i * 10}
          width={10}
          height={80}
          {...franja(i, apagado)}
        />
      ))}
      <g className={estilos.cal}>
        <rect x={0.5} y={0.5} width={119} height={79} />
        <line x1={60} y1={0.5} x2={60} y2={79.5} />
        <circle cx={60} cy={40} r={10} />
        <rect x={0.5} y={18} width={17.5} height={44} />
        <rect x={0.5} y={30} width={5.5} height={20} />
        <rect x={102} y={18} width={17.5} height={44} />
        <rect x={114} y={30} width={5.5} height={20} />
        <path d="M18 32a10 10 0 0 1 0 16M102 32a10 10 0 0 0 0 16" />
      </g>
    </g>
  )
}
