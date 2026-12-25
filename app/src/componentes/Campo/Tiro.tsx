import { nombreSeleccion } from '../../estilos/selecciones'
import { esGol, minutoDeJuego } from '../../replay/juego'
import type { Jugada } from '../../replay/useReplay'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/** Área proporcional al xG, con un mínimo para que se vea. Sin xG, tamaño fijo y trazo
 * discontinuo: no se inventa un tamaño que parezca un xG. */
const radio = (xg: number | null) => Math.max(0.9, 5.2 * Math.sqrt(xg ?? 0.1))

/** En móvil (medio campo ampliado) el radio mínimo y el borde son mayores para leerse. */
const radioLegible = (xg: number | null) => Math.max(1.5, 3.2 * Math.sqrt(xg ?? 0.1))

/**
 * Un tiro: gol relleno en amarillo con anillo; fallado, solo el contorno.
 * Con `legible` (móvil) el radio mínimo es mayor y el borde de los tiros sin gol más marcado.
 */
export default function Tiro({
  tiro,
  lados,
  legible = false,
}: {
  tiro: Jugada
  lados: Lados
  legible?: boolean
}) {
  if (tiro.x === null || tiro.y === null) return null
  const [x, y] = lados.punto(tiro.seleccion, tiro.x, tiro.y)
  const r = legible ? radioLegible(tiro.xg) : radio(tiro.xg)
  const discontinuo = tiro.xg === null ? '1 0.7' : undefined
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
          <circle className={estilos.anillo} cx={x} cy={y} r={r + 1.4} strokeDasharray={discontinuo} />
          <circle cx={x} cy={y} r={r} fill="var(--amarilla)" />
        </>
      ) : (
        <>
          <circle
            className={estilos.halo}
            cx={x}
            cy={y}
            r={r}
            strokeWidth={legible ? 2 : undefined}
          />
          <circle
            cx={x}
            cy={y}
            r={r}
            fill="transparent"
            stroke={lados.colorDe(tiro.seleccion)}
            strokeWidth={legible ? 0.9 : 0.7}
            strokeDasharray={discontinuo}
          />
        </>
      )}
    </g>
  )
}
