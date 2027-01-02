import { useId, type CSSProperties } from 'react'

import { TIEMPOS } from '../../replay/gol'
import type { Jugada } from '../../replay/useReplay'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/** Los palos de la portería, en las coordenadas de StatsBomb. */
const PALOS: [number, number] = [36, 44]
/** Separación entre las tres líneas de la red, hacia dentro del campo. */
const HONDO_RED = 1.4
/** Papelillos del gol: salen de la portería en abanico, con su ángulo y su distancia. */
const PAPELILLOS = Array.from({ length: 34 }, (_, i) => ({
  angulo: ((i * 137.508) % 180) - 90, // repartidos sin agruparse (ángulo áureo)
  lejos: 10 + ((i * 53) % 17),
  giro: (i * 97) % 360,
  retraso: (i % 6) * 18,
  color: i % 3,
}))

/** Los tiempos de `TIEMPOS` llegan al CSS como variables: una sola fuente de verdad. */
const tiempos = {
  '--gol-tiro': `${TIEMPOS.tiro}ms`,
  '--gol-destello': `${TIEMPOS.destello}ms`,
} as CSSProperties

const entre =(valor: number, [minimo, maximo]: [number, number]) =>
  Math.min(Math.max(valor, minimo), maximo)

/**
 * La jugada del gol (T802), con los tiempos de `TIEMPOS` en `Campo.module.css`: el pase
 * previo se traza, luego el tiro en amarillo hasta la portería, y allí el destello radial
 * y la red que vibra. Un gol en propia puerta no trae tiro: solo la portería.
 */
export default function JugadaGol({
  gol,
  previo,
  lados,
}: {
  gol: Jugada
  previo?: Jugada
  lados: Lados
}) {
  const id = useId()
  // La portería que se ataca es siempre la de x = 120 de la selección que marca.
  const [metaX, metaY] = lados.punto(gol.seleccion, 120, entre(gol.fin_y ?? 40, PALOS))
  const haciaDentro = metaX > 60 ? -1 : 1
  const [red1, red2] = [lados.punto(gol.seleccion, 120, PALOS[0])[1], lados.punto(gol.seleccion, 120, PALOS[1])[1]]

  const flecha = (jugada: Jugada, clase: string, color: 'cal' | 'amarilla', ancho: number, hasta?: [number, number]) => {
    const { seleccion, x, y, fin_x, fin_y } = jugada
    if (x === null || y === null) return null
    const destino = hasta ?? (fin_x !== null && fin_y !== null ? lados.punto(seleccion, fin_x, fin_y) : null)
    if (!destino) return null
    const [x1, y1] = lados.punto(seleccion, x, y)
    return (
      <line
        className={clase}
        x1={x1}
        y1={y1}
        x2={destino[0]}
        y2={destino[1]}
        pathLength={1}
        stroke={`var(--${color})`}
        strokeWidth={ancho}
        markerEnd={`url(#${id}${color})`}
      />
    )
  }
  const origen = gol.x !== null && gol.y !== null ? lados.punto(gol.seleccion, gol.x, gol.y) : null
  const colores = [lados.colorDe(gol.seleccion), 'var(--amarilla)', 'var(--cal)']

  return (
    <g data-gol-activo={gol.n} aria-hidden="true" style={tiempos}>
      <defs>
        {(['cal', 'amarilla'] as const).map((color) => (
          <marker
            key={color}
            id={`${id}${color}`}
            viewBox="0 0 6 6"
            refX={5}
            refY={3}
            markerWidth={5}
            markerHeight={5}
            orient="auto"
          >
            <path d="M0 0L6 3L0 6z" fill={`var(--${color})`} />
          </marker>
        ))}
      </defs>
      {previo && flecha(previo, estilos.golPase, 'cal', 0.7)}
      {flecha(gol, estilos.golTiro, 'amarilla', 1, [metaX, metaY])}
      {origen && (
        <circle className={estilos.golOrigen} cx={origen[0]} cy={origen[1]} r={1.1} fill="var(--amarilla)" />
      )}
      <g className={estilos.golRed}>
        {[1, 2, 3].map((k) => (
          <line
            key={k}
            className={estilos.golHilo}
            style={{ animationDelay: `${TIEMPOS.destello + k * 20}ms` }}
            x1={metaX + haciaDentro * k * HONDO_RED}
            y1={red1}
            x2={metaX + haciaDentro * k * HONDO_RED}
            y2={red2}
          />
        ))}
      </g>
      <circle className={estilos.golDestello} cx={metaX} cy={metaY} r={14} fill="var(--amarilla)" />
      <circle className={estilos.golOnda} cx={metaX} cy={metaY} r={8} />
      {/* Los papelillos salen de la red hacia el campo, en los colores de quien marca. */}
      <g className={estilos.golPapelillos}>
        {PAPELILLOS.map((p, i) => {
          const radianes = (p.angulo * Math.PI) / 180
          const dx = Math.cos(radianes) * p.lejos * haciaDentro
          const dy = Math.sin(radianes) * p.lejos
          return (
            <rect
              key={i}
              x={metaX - 0.45}
              y={metaY - 0.25}
              width={0.9}
              height={0.5}
              fill={colores[p.color]}
              style={
                {
                  '--dx': `${dx}px`,
                  '--dy': `${dy}px`,
                  '--giro': `${p.giro + 360}deg`,
                  animationDelay: `calc(var(--gol-destello) + ${p.retraso}ms)`,
                } as CSSProperties
              }
            />
          )
        })}
      </g>
      <text className={estilos.golTexto} x={60} y={44}>
        GOL
      </text>
    </g>
  )
}
