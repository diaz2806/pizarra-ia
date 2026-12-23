// Diagrama de flujo en SVG propio: una fila de cajas unidas por flechas que se trazan
// (`stroke-dashoffset`). En pantallas estrechas la fila pasa a columna, con el mismo texto.
import estilos from './ComoFunciona.module.css'

export interface Nodo {
  titulo: string
  /** Hasta tres líneas cortas (≤ 24 caracteres). */
  lineas: string[]
  /** El sello del Crítico: caja verde. */
  sello?: boolean
}

interface Props {
  nodos: Nodo[]
  /** Cuántas cajas se ven (y por tanto cuántas flechas están trazadas). */
  hasta: number
  /** Caja resaltada (el paso en curso). */
  activo?: number
  /** Rótulo de la banda que cruza todo el diagrama (Airflow). */
  banda?: string
  /** Las cajas y flechas entran una tras otra, con retraso creciente. */
  escalonado?: boolean
  /** Fila (pantalla ancha) o columna (estrecha). */
  vertical: boolean
  etiqueta: string
}

const ALTO = 100
const MARGEN = 10
const BANDA = 36

export default function Flujo({ nodos, hasta, activo, banda, escalonado = false, vertical, etiqueta }: Props) {
  const ancho = vertical ? 300 : 190
  const hueco = vertical ? 36 : 44
  const arriba = banda ? BANDA + 18 : 0
  const anchoTotal = vertical ? ancho + 2 * MARGEN : nodos.length * ancho + (nodos.length - 1) * hueco + 2 * MARGEN
  const altoTotal = vertical
    ? arriba + nodos.length * ALTO + (nodos.length - 1) * hueco + 2 * MARGEN
    : arriba + ALTO + 2 * MARGEN
  const origen = (i: number) =>
    vertical
      ? { x: MARGEN, y: MARGEN + arriba + i * (ALTO + hueco) }
      : { x: MARGEN + i * (ancho + hueco), y: MARGEN + arriba }
  const retraso = (i: number) => (escalonado ? { transitionDelay: `${i * 0.55}s` } : undefined)

  return (
    <svg
      className={estilos.diagrama}
      viewBox={`0 0 ${anchoTotal} ${altoTotal}`}
      role="img"
      aria-label={`${etiqueta}: ${nodos.map((n) => `${n.titulo}, ${n.lineas.join(', ')}`).join('; después ')}.`}
      data-nodos={hasta}
    >
      {banda && (
        <g className={`${estilos.nodo} ${hasta > 0 ? estilos.dentro : ''}`} style={retraso(0)}>
          <rect className={estilos.banda} x={MARGEN} y={MARGEN} width={anchoTotal - 2 * MARGEN} height={BANDA} rx="8" />
          <text className={estilos.bandaTexto} x={anchoTotal / 2} y={MARGEN + BANDA / 2 + 5}>
            {banda}
          </text>
          {!vertical &&
            nodos.map((_, i) => (
              <line
                key={i}
                className={estilos.hilo}
                x1={origen(i).x + ancho / 2}
                y1={MARGEN + BANDA}
                x2={origen(i).x + ancho / 2}
                y2={origen(i).y}
              />
            ))}
        </g>
      )}
      {nodos.map((nodo, i) => {
        const { x, y } = origen(i)
        const clases = [
          estilos.nodo,
          i < hasta && estilos.dentro,
          i === activo && estilos.activo,
          nodo.sello && estilos.sello,
        ]
          .filter(Boolean)
          .join(' ')
        return (
          <g key={nodo.titulo} className={clases} style={retraso(i)}>
            <rect className={estilos.caja} x={x} y={y} width={ancho} height={ALTO} rx="10" />
            <text className={estilos.titulo} x={x + 14} y={y + 28}>
              {nodo.titulo}
            </text>
            {nodo.lineas.map((linea, j) => (
              <text key={j} className={estilos.linea} x={x + 14} y={y + 52 + j * 18}>
                {linea}
              </text>
            ))}
          </g>
        )
      })}
      {nodos.slice(1).map((_, i) => {
        const a = origen(i)
        const b = origen(i + 1)
        const d = vertical
          ? `M${a.x + ancho / 2},${a.y + ALTO + 2} V${b.y - 2} M${a.x + ancho / 2 - 6},${b.y - 9} L${a.x + ancho / 2},${b.y - 2} L${a.x + ancho / 2 + 6},${b.y - 9}`
          : `M${a.x + ancho + 2},${a.y + ALTO / 2} H${b.x - 2} M${b.x - 9},${a.y + ALTO / 2 - 6} L${b.x - 2},${a.y + ALTO / 2} L${b.x - 9},${a.y + ALTO / 2 + 6}`
        return (
          <path
            key={i}
            className={`${estilos.flecha} ${i + 1 < hasta ? estilos.trazada : ''}`}
            d={d}
            pathLength={1}
            style={escalonado ? { transitionDelay: `${i * 0.55 + 0.3}s` } : undefined}
          />
        )
      })}
    </svg>
  )
}
