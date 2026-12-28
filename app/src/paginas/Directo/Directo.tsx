import { useState } from 'react'
import { Link } from 'react-router-dom'

import { api, modoDemo, usaMocks, type Consulta, type PartidoDirecto } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import { nombreSeleccion } from '../../estilos/selecciones'
import { fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import { useRefresco } from '../../useRefresco'
import { useTituloPagina } from '../../useTituloPagina'
import SinConexion from '../SinConexion/SinConexion'
import { enJuego, esFinal, textoDeEstado } from './estado'
import { SinDirectos, SoloEnLocal } from './SoloEnLocal'
import estilos from './Directo.module.css'

function Fila({ partido }: { partido: PartidoDirecto }) {
  const vivo = enJuego(partido.estado)
  // Un directo terminado se ve con el replay de siempre; uno en juego, con su flujo.
  const destino = esFinal(partido.estado) ? `/partido/${partido.id}` : `/directo/${partido.id}`
  return (
    <li>
      <Link to={destino} className={estilos.fila}>
        <span className={estilos.equipoFila}>
          <Bandera seleccion={partido.local} />
          {nombreSeleccion(partido.local)}
        </span>
        <span className={estilos.golesFila}>
          {partido.goles_local}–{partido.goles_visitante}
        </span>
        <span className={`${estilos.equipoFila} ${estilos.visitanteFila}`}>
          {nombreSeleccion(partido.visitante)}
          <Bandera seleccion={partido.visitante} />
        </span>
        <span className={estilos.estadoFila}>
          <span>
            {vivo && <i className={estilos.punto} aria-hidden="true" />}
            {textoDeEstado(partido.estado, partido.minuto)}
          </span>
          <span className={estilos.fechaFila}>{fechaCorta(partido.fecha)}</span>
        </span>
      </Link>
    </li>
  )
}

/** `/directo`: los partidos en directo y los ya grabados. */
export default function Directo() {
  useTituloPagina('En directo')
  const consulta = useConsulta(() => api.directo(), 'directo')
  const { error, sinConexion, reintentar } = consulta
  // Cada minuto, con la pestaña a la vista, se relee la lista sin pasar por «Cargando…».
  // Con los datos de ejemplo o en la demo estática la lista no cambia: no se relee.
  const [fresca, setFresca] = useState<Consulta<PartidoDirecto[]>>()
  useRefresco(() => void api.directo().then(setFresca, () => undefined), !modoDemo && !usaMocks)
  const datos = consulta.datos && (fresca ?? consulta.datos)

  if (error && sinConexion) return <SinConexion alReintentar={reintentar} />
  const partidos = [...(datos?.datos ?? [])].sort(
    (a, b) => Number(enJuego(b.estado)) - Number(enJuego(a.estado)) || b.actualizado.localeCompare(a.actualizado),
  )
  const enCurso = partidos.filter((partido) => !esFinal(partido.estado))
  const grabados = partidos.filter((partido) => esFinal(partido.estado))

  return (
    <main className={estilos.pagina}>
      <h1>En directo</h1>
      <p className={estilos.aviso}>En directo no hay posiciones: solo eventos y estadísticas.</p>
      {error ? (
        <Hueco estado="error" texto={`No se han podido cargar los directos. ${error}.`} alReintentar={reintentar} />
      ) : !datos ? (
        <Hueco forma="filas" texto="Cargando los directos…" />
      ) : modoDemo ? (
        <SoloEnLocal />
      ) : partidos.length === 0 ? (
        <SinDirectos />
      ) : (
        <>
          {enCurso.length > 0 && (
            <section className={`panel ${estilos.lista}`} aria-label="Partidos en curso">
              <div className="con-fuente">
                <h2>En curso</h2>
                <ChipFuente fuente={datos.fuente} />
              </div>
              <ul>{enCurso.map((partido) => <Fila key={partido.id} partido={partido} />)}</ul>
            </section>
          )}
          {grabados.length > 0 && (
            <section className={`panel ${estilos.lista}`} aria-label="Partidos grabados">
              <div className="con-fuente">
                <h2>Grabados</h2>
                {enCurso.length === 0 && <ChipFuente fuente={datos.fuente} />}
              </div>
              <p className={estilos.ayuda}>Un directo terminado se ve con el replay de siempre.</p>
              <ul>{grabados.map((partido) => <Fila key={partido.id} partido={partido} />)}</ul>
            </section>
          )}
        </>
      )}
    </main>
  )
}
