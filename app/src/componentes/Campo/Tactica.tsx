import type { Bloque, TramoTactico } from '../../api'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

export type Fase = 'con' | 'sin'

/** Una cifra en español con `d` decimales. */
export const cifra = (n: number, d = 0) =>
  n.toLocaleString('es-ES', { minimumFractionDigits: d, maximumFractionDigits: d })

/** Los tres carriles, atacando hacia x = 120: y = 0 es la banda izquierda. */
const CARRILES = [
  ['izquierda', 80 / 6],
  ['centro', 40],
  ['derecha', 80 - 80 / 6],
] as const

/** El bloque de la selección (360): un rectángulo del 10 % al 90 % de sus jugadores. */
function Rectangulo({ bloque, seleccion, lados, color }: { bloque: Bloque; seleccion: string; lados: Lados; color: string }) {
  const [ax, ay] = lados.punto(seleccion, bloque.x_min, bloque.y_min)
  const [bx, by] = lados.punto(seleccion, bloque.x_max, bloque.y_max)
  return (
    <rect
      className={estilos.bloque}
      data-bloque
      x={Math.min(ax, bx)}
      y={Math.min(ay, by)}
      width={Math.abs(bx - ax)}
      height={Math.abs(by - ay)}
      fill={color}
      stroke={color}
    >
      <title>{`Bloque: ${cifra(bloque.profundidad)} m de largo y ${cifra(bloque.ancho)} m de ancho`}</title>
    </rect>
  )
}

/** Capa «Táctica»: sin balón, dónde presiona; con balón, por dónde progresa. Y su bloque (360). */
export default function Tactica({
  tramo,
  fase,
  seleccion,
  lados,
}: {
  tramo: TramoTactico
  fase: Fase
  seleccion: string
  lados: Lados
}) {
  const color = lados.colorDe(seleccion)
  const bloque = tramo.bloque?.[fase] ?? null
  const { con_balon: con, sin_balon: sin } = tramo
  // El grosor es relativo al carril más usado: así se ve por dónde sale de verdad.
  const mayor = Math.max(con.izquierda, con.centro, con.derecha, 1)
  return (
    <g data-capa="tactica" data-fase={fase}>
      {bloque && <Rectangulo bloque={bloque} seleccion={seleccion} lados={lados} color={color} />}
      {fase === 'sin' &&
        sin.puntos.map(([x, y], i) => {
          const [px, py] = lados.punto(seleccion, x, y)
          return <circle key={i} className={estilos.presion} cx={px} cy={py} r={1.1} fill={color} />
        })}
      {fase === 'con' &&
        CARRILES.map(([carril, y]) => {
          const cuantas = con[carril]
          const parte = con.progresiones ? cuantas / con.progresiones : 0
          const peso = cuantas / mayor
          const [x1, y1] = lados.punto(seleccion, 34, y)
          const [x2, y2] = lados.punto(seleccion, 96, y)
          const sentido = x2 > x1 ? 1 : -1
          return (
            <g key={carril} data-carril={carril} opacity={0.35 + 0.65 * peso}>
              <line
                className={estilos.carril}
                x1={x1}
                y1={y1}
                x2={x2 - sentido * 3}
                y2={y2}
                stroke={color}
                strokeWidth={1 + peso * 4}
              />
              <path
                d={`M${x2} ${y2} l${-sentido * 4.5} -${2 + peso * 3} v${4 + peso * 6} Z`}
                fill={color}
              />
              <text className={estilos.porcentajeCarril} x={(x1 + x2) / 2} y={y1 - 2.5 - peso * 3} textAnchor="middle">
                {`${Math.round(parte * 100)} %`}
                <title>{`${cuantas} de ${con.progresiones} progresiones por la ${carril === 'centro' ? 'zona central' : `banda ${carril}`}`}</title>
              </text>
            </g>
          )
        })}
    </g>
  )
}
