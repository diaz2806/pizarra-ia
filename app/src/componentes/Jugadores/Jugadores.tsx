import { Link } from 'react-router-dom'

import { api, type Partido, type XtDeJugador } from '../../api'
import { coloresPartido, nombreSeleccion } from '../../estilos/selecciones'
import { useConsulta } from '../../useConsulta'
import CamisetaJugador from '../Camiseta/CamisetaJugador'
import ChipFuente from '../ChipFuente/ChipFuente'
import Hueco from '../Hueco/Hueco'
import estilos from './Jugadores.module.css'
import { nombreCorto } from '../../estilos/nombres'

/** El apodo si lo hay («Lamine Yamal»); si no, la última palabra del nombre. */
/** El nombre corto del ranking: el de toda la app (`nombreCorto`). */
export const apellido = (fila: Pick<XtDeJugador, 'jugador' | 'apodo'>) => nombreCorto(fila)

const decimal = (n: number) =>
  n.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/** Los 5 jugadores de cada selección con más xT del partido, con enlace a su página. */
export default function Jugadores({ partido }: { partido: Partido }) {
  const { id, local, visitante } = partido
  const { datos, error, reintentar } = useConsulta(() => api.xtJugadores(id), id)
  const colores = coloresPartido(local, visitante)

  const titulo = (
    <div className="con-fuente">
      <h2>
        Quién generó más peligro<span className="sub">todo el partido</span>
      </h2>
      {datos && <ChipFuente fuente={datos.fuente} />}
    </div>
  )

  if (error)
    return (
      <>
        {titulo}
        <Hueco
          estado="error"
          texto={`No se ha podido cargar el ranking de xT. ${error}.`}
          alReintentar={reintentar}
        />
      </>
    )
  if (!datos)
    return (
      <>
        {titulo}
        <Hueco forma="filas" texto="Cargando los jugadores…" />
      </>
    )
  if (datos.datos.length === 0)
    return (
      <>
        {titulo}
        <Hueco estado="vacio" texto="Este partido no tiene xT por jugador." />
      </>
    )

  return (
    <>
      {titulo}
      <p className="sub">Los 5 de cada selección con más xT del partido (amenaza de sus acciones).</p>
      <div className={estilos.selecciones}>
        {[local, visitante].map((seleccion, lado) => {
          const color = colores[lado]!
          const filas = datos.datos.filter((fila) => fila.seleccion === seleccion)
          // Solo una proporción visual: la cifra es la del servidor.
          const maximo = Math.max(...filas.map((fila) => fila.xt), 0)
          return (
            <section key={seleccion} aria-label={`Jugadores de ${nombreSeleccion(seleccion)}`}>
              <h3 className={estilos.seleccion}>{nombreSeleccion(seleccion)}</h3>
              {filas.length === 0 ? (
                <p className="sub">Sin datos de xT.</p>
              ) : (
                <ol className={estilos.filas}>
                  {filas.map((fila) => (
                    <li key={fila.jugador_id}>
                      <Link
                        to={`/partido/${id}/jugador/${fila.jugador_id}`}
                        className={estilos.fila}
                      >
                        <span className="solo-lectores">
                          {`${apellido(fila)}, ${fila.dorsal !== null ? `dorsal ${fila.dorsal}, ` : ''}xT ${decimal(fila.xt)}. Ver su página`}
                        </span>
                        <CamisetaJugador dorsal={fila.dorsal} color={color} />
                        <span className={estilos.nombre} aria-hidden="true">
                          {apellido(fila)}
                        </span>
                        <span className={estilos.cifra} aria-hidden="true">
                          {decimal(fila.xt)}
                        </span>
                        <span className={estilos.barra} aria-hidden="true">
                          <span
                            className={estilos.relleno}
                            style={{
                              width: `${maximo > 0 ? Math.max((fila.xt / maximo) * 100, 2) : 0}%`,
                              background: color,
                            }}
                          />
                        </span>
                      </Link>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          )
        })}
      </div>
    </>
  )
}
