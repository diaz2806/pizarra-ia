import { nombreSeleccion } from '../../estilos/selecciones'
import { esGol, minutoDeJuego } from '../../replay/juego'
import type { Jugada } from '../../replay/useReplay'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/** Área proporcional al xG, con un mínimo para que se vea. */
const radio = (xg: number | null) => Math.max(0.9, 5.2 * Math.sqrt(xg ?? 0.1))

/** Un tiro: gol relleno en amarillo con anillo; fallado, solo el contorno. */
export default function Tiro({ tiro, lados }: { tiro: Jugada; lados: Lados }) {
  if (tiro.x === null || tiro.y === null) return null
  const [x, y] = lados.punto(tiro.seleccion, tiro.x, tiro.y)
  const r = radio(tiro.xg)
  const detalle = [
    `${esGol(tiro) ? 'Gol' : 'Tiro'} de ${nombreSeleccion(tiro.seleccion)}`,
    tiro.jugador,
    minutoDeJuego(tiro),
    tiro.xg === null ? null : `xG ${tiro.xg.toFixed(2).replace('.', ',')}`,
  ]
    .filter(Boolean)
    .join(', ')

  return (
    <g>
      <title>{detalle}</title>
      {esGol(tiro) ? (
        <>
          <circle className={estilos.anillo} cx={x} cy={y} r={r + 1.4} />
          <circle cx={x} cy={y} r={r} fill="var(--amarilla)" />
        </>
      ) : (
        <>
          <circle className={estilos.halo} cx={x} cy={y} r={r} />
          <circle
            cx={x}
            cy={y}
            r={r}
            fill="transparent"
            stroke={lados.colorDe(tiro.seleccion)}
            strokeWidth={0.7}
          />
        </>
      )}
    </g>
  )
}
