import { Link } from 'react-router-dom'

import type { NodoRed, RedPases } from '../../api'
import { textoSobre } from '../../estilos/selecciones'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/** Con menos pases entre dos jugadores no se pinta enlace: no se leería nada. */
export const MINIMO_ENLACE = 3

/** Pases entre cada pareja, sumando los dos sentidos. */
function parejas(red: RedPases) {
  const nodos = new Map(red.nodos.map((nodo) => [nodo.jugador_id, nodo]))
  const suma = new Map<string, { a: NodoRed; b: NodoRed; pases: number }>()
  for (const { de_id, a_id, pases } of red.aristas) {
    const [menor, mayor] = de_id < a_id ? [de_id, a_id] : [a_id, de_id]
    const a = nodos.get(menor)
    const b = nodos.get(mayor)
    if (!a || !b) continue
    const clave = `${menor}-${mayor}`
    suma.set(clave, { a, b, pases: pases + (suma.get(clave)?.pases ?? 0) })
  }
  return [...suma.entries()].filter(([, pareja]) => pareja.pases >= MINIMO_ENLACE)
}

/** Cada jugador, con su dorsal, en la posición media desde la que pasa. */
export default function Red({
  red,
  partidoId,
  seleccion,
  lados,
}: {
  red: RedPases
  partidoId: number
  seleccion: string
  lados: Lados
}) {
  const color = lados.colorDe(seleccion)
  const punto = ({ x, y }: NodoRed) => lados.punto(seleccion, x, y)

  return (
    <>
      {parejas(red).map(([clave, { a, b, pases }]) => {
        const [x1, y1] = punto(a)
        const [x2, y2] = punto(b)
        return (
          <line
            key={clave}
            x1={x1}
            y1={y1}
            x2={x2}
            y2={y2}
            stroke="var(--cal)"
            strokeOpacity={0.65}
            strokeWidth={0.12 * pases}
            strokeLinecap="round"
          >
            <title>
              {a.jugador} y {b.jugador}: {pases} pases
            </title>
          </line>
        )
      })}
      {red.nodos.map((nodo) => {
        const [x, y] = punto(nodo)
        return (
          // Cada nodo lleva a la página del jugador en este partido. Para el teclado y los
          // lectores de pantalla está la lista de jugadores bajo el campo (`Campo`).
          <Link
            key={nodo.jugador_id}
            to={`/partido/${partidoId}/jugador/${nodo.jugador_id}`}
            className={estilos.nodo}
            tabIndex={-1}
            aria-hidden="true"
          >
            <title>
              {nodo.jugador}: {nodo.pases} pases
            </title>
            <circle className={estilos.jugador} cx={x} cy={y} r={3.6} fill={color} stroke="var(--estadio)" strokeWidth={0.5} />
            {/* Sin dorsal en el origen (Wyscout lo da como 0), las iniciales del jugador. */}
            <text className={estilos.dorsal} x={x} y={y} fill={textoSobre(color)}>
              {nodo.dorsal || iniciales(nodo.jugador)}
            </text>
          </Link>
        )
      })}
    </>
  )
}

/** «Luka Modrić» → LM; «Pogba» → PO. */
export function iniciales(nombre: string): string {
  const palabras = nombre.trim().split(/\s+/)
  if (palabras.length === 1) return palabras[0].slice(0, 2).toUpperCase()
  return (palabras[0][0] + palabras[palabras.length - 1][0]).toUpperCase()
}
