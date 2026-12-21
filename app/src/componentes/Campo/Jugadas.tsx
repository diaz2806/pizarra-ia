import { useId } from 'react'

import { esGol, esTiro } from '../../replay/juego'
import { DURA_GOL, type Jugada, type Replay } from '../../replay/useReplay'
import estilos from './Campo.module.css'
import type { Lados } from './lados'
import Tiro from './Tiro'

/** Segundos de juego entre un pase y el tiro al que lleva. */
const LLEVA_A_TIRO = 10

/** El último pase completado de cada selección antes de cada uno de sus tiros. */
function pasesDeTiro(recientes: Jugada[]): Set<number> {
  const claves = new Set<number>()
  recientes.forEach((tiro, i) => {
    if (tiro.tipo !== 'Shot') return
    for (let j = i - 1; j >= 0; j -= 1) {
      const antes = recientes[j]!
      if (antes.periodo !== tiro.periodo || tiro.t - antes.t > LLEVA_A_TIRO) return
      if (antes.tipo === 'Pass' && antes.seleccion === tiro.seleccion && !antes.resultado) {
        claves.add(antes.n)
        return
      }
    }
  })
  return claves
}

/** Los pases y tiros de los últimos segundos, que se trazan y se desvanecen. */
export default function Jugadas({ replay, lados }: { replay: Replay; lados: Lados }) {
  const { recientes, t, ventana } = replay
  const id = useId()
  const claves = pasesDeTiro(recientes)

  return (
    <>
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
      {recientes.map((jugada) => {
        const { n, seleccion, x, y, fin_x, fin_y, resultado, tipo } = jugada
        const dura = esGol(jugada) ? ventana * DURA_GOL : ventana
        const edad = t - jugada.t
        if (edad > dura || (tipo !== 'Pass' && !esTiro(jugada))) return null

        const destacado = tipo === 'Shot' || claves.has(n)
        const fallado = tipo === 'Pass' && resultado !== null
        let flecha = null
        if (x !== null && y !== null && fin_x !== null && fin_y !== null) {
          const [x1, y1] = lados.punto(seleccion, x, y)
          const [x2, y2] = lados.punto(seleccion, fin_x, fin_y)
          const color = destacado ? 'amarilla' : 'cal'
          flecha = (
            <>
              <line
                className={`${fallado ? estilos.fallado : estilos.pase} ${destacado ? estilos.destacada : estilos.flecha}`}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                pathLength={fallado ? undefined : 1}
                stroke={`var(--${color})`}
                strokeWidth={destacado ? 0.7 : 0.45}
                markerEnd={`url(#${id}${color})`}
              />
              <circle
                className={estilos.origen}
                cx={x1}
                cy={y1}
                r={0.9}
                fill={lados.colorDe(seleccion)}
              />
            </>
          )
        }

        return (
          <g key={n} opacity={1 - 0.85 * (edad / dura)}>
            {flecha}
            {esTiro(jugada) && <Tiro tiro={jugada} lados={lados} />}
          </g>
        )
      })}
    </>
  )
}
