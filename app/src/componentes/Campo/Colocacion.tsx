import type { ColocacionFase, JugadorSeguido } from '../../api'
import { textoSobre } from '../../estilos/selecciones'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/** «Lionel Andrés Messi Cuccittini» → «Messi»: el apellido que se canta (la tercera palabra si hay cuatro). */
export function apellido(nombre: string): string {
  const palabras = nombre.trim().split(/\s+/)
  if (palabras.length >= 4) return palabras[palabras.length - 2]!
  return palabras[palabras.length - 1]!
}

/**
 * Capa «Colocación» (ADR 0020): la posición media de cada jugador de una selección en el
 * tramo, con balón o sin él, y sus líneas según el dibujo que devuelve la API («4-4-2»: los
 * de campo, de atrás adelante, en grupos de 4, 4 y 2).
 */
export default function Colocacion({
  fase,
  seleccion,
  jugadores,
  lados,
}: {
  fase: ColocacionFase
  seleccion: string
  jugadores: Record<string, JugadorSeguido>
  lados: Lados
}) {
  const color = lados.colorDe(seleccion)
  const texto = textoSobre(color)
  const sitio = (x: number, y: number) => lados.punto(seleccion, x, y)
  const campo = fase.jugadores.filter(([dorsal]) => !jugadores[String(dorsal)]?.portero)
  const ordenados = [...campo].sort((a, b) => a[1] - b[1])
  const grupos: (typeof campo)[] = []
  let desde = 0
  for (const cuantos of (fase.dibujo ?? '').split('-').map(Number).filter(Boolean)) {
    grupos.push(ordenados.slice(desde, desde + cuantos).sort((a, b) => a[2] - b[2]))
    desde += cuantos
  }
  return (
    <g data-capa="colocacion">
      {grupos.map((linea, i) =>
        linea.length > 1 ? (
          <polyline
            key={i}
            className={estilos.lineaEquipo}
            stroke={color}
            points={linea.map(([, x, y]) => sitio(x, y).join(',')).join(' ')}
          />
        ) : null,
      )}
      {fase.jugadores.map(([dorsal, x, y]) => {
        const [px, py] = sitio(x, y)
        const jugador = jugadores[String(dorsal)]
        return (
          <g key={dorsal} transform={`translate(${px} ${py})`} data-dorsal={dorsal}>
            <title>{jugador?.nombre ?? `Dorsal ${dorsal}`}</title>
            <circle className={estilos.seguido} r={2.2} fill={color} />
            <text className={estilos.dorsalSeguido} fill={texto} aria-hidden="true">
              {dorsal}
            </text>
            {jugador && (
              <text className={estilos.nombreColocado} y={4.4} aria-hidden="true">
                {apellido(jugador.nombre)}
              </text>
            )}
          </g>
        )
      })}
    </g>
  )
}
