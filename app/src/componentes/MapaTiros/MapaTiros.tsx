import { api, type Partido, type TiroDePartido } from '../../api'
import { coloresPartido, nombreSeleccion } from '../../estilos/selecciones'
import type { Jugada } from '../../replay/useReplay'
import { useConsulta } from '../../useConsulta'
import ChipFuente from '../ChipFuente/ChipFuente'
import Cesped from '../Campo/Cesped'
import { lados } from '../Campo/lados'
import Tiro from '../Campo/Tiro'
import Hueco from '../Hueco/Hueco'
import estilos from '../Campo/Campo.module.css'

/** `Tiro` pinta jugadas del replay: un tiro del partido se presenta como una de ellas. */
const comoJugada = (tiro: TiroDePartido, n: number): Jugada => ({
  ...tiro,
  tipo: 'Shot',
  fin_x: null,
  fin_y: null,
  n,
  t: 0,
})

/** Todos los tiros del partido sobre el campo, con el área proporcional al xG. */
export default function MapaTiros({ partido }: { partido: Partido }) {
  const { id, local, visitante } = partido
  const { datos, error, reintentar } = useConsulta(() => api.tiros(id), id)
  const colores = coloresPartido(local, visitante)
  const campo = lados(local, visitante, colores)

  const titulo = (
    <div className="con-fuente">
      <h2>Mapa de tiros</h2>
      {datos && <ChipFuente fuente={datos.fuente} />}
    </div>
  )

  if (error)
    return (
      <>
        {titulo}
        <Hueco
          estado="error"
          texto={`No se han podido cargar los tiros. ${error}.`}
          alReintentar={reintentar}
        />
      </>
    )
  if (!datos)
    return (
      <>
        {titulo}
        <Hueco forma="campo" texto="Cargando los tiros…" />
      </>
    )
  if (datos.datos.length === 0)
    return (
      <>
        {titulo}
        <Hueco estado="vacio" texto="Este partido no tiene tiros registrados." />
      </>
    )

  const tiros = datos.datos
  const goles = tiros.filter((tiro) => tiro.es_gol).length
  const resumen = `Mapa de tiros: ${tiros.length} tiros y ${goles} goles. Cada selección ataca hacia su portería.`

  return (
    <>
      {titulo}
      <div className={estilos.marco}>
        <svg viewBox="0 0 120 80" role="img" aria-label={resumen}>
          <Cesped />
          {tiros.map((tiro, i) => (
            <Tiro key={i} tiro={comoJugada(tiro, i)} lados={campo} />
          ))}
        </svg>
      </div>
      <div className={estilos.leyenda}>
        {[local, visitante].map((seleccion) => (
          <span key={seleccion}>
            <i
              className={estilos.punto}
              style={{ border: `1.5px solid ${campo.colorDe(seleccion)}` }}
            />
            {nombreSeleccion(seleccion)}
          </span>
        ))}
        <span>
          <i className={estilos.punto} style={{ background: 'var(--amarilla)' }} />
          Gol
        </span>
        <span>Tamaño = xG</span>
        <span>Círculo vacío = tiro sin gol</span>
      </div>
    </>
  )
}
