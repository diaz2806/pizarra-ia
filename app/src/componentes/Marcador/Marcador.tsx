import type { Consulta, Partido } from '../../api'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { FASES, fechaLarga } from '../../fechas'
import Bandera from '../Bandera/Bandera'
import ChipFuente from '../ChipFuente/ChipFuente'
import estilos from './Marcador.module.css'

/** Rótulo de televisión. El minuto y los goleadores llegan con el replay. */
export default function Marcador({ partido }: { partido: Consulta<Partido> }) {
  const { local, visitante, goles_local, goles_visitante, fase, fecha } = partido.datos
  const [colorLocal, colorVisitante] = coloresPartido(local, visitante)

  return (
    <section className={estilos.marcador} aria-label="Marcador">
      <h1 className="solo-lectores">
        {nombreSeleccion(local)} {goles_local}, {nombreSeleccion(visitante)} {goles_visitante}
      </h1>
      <div className={estilos.equipo} style={{ borderLeftColor: colorLocal }}>
        <Bandera seleccion={local} />
        <div>
          <span className={estilos.sigla}>{sigla(local)}</span>
          <span className={estilos.nombre}>{nombreSeleccion(local)}</span>
        </div>
      </div>
      <div className={estilos.centro}>
        <div className={estilos.resultado} aria-hidden="true">
          <span>{goles_local}</span>
          <span className={estilos.guion}>–</span>
          <span>{goles_visitante}</span>
        </div>
        <p className={estilos.contexto}>
          {FASES[fase] ?? fase}, {fechaLarga(fecha)}
        </p>
        <ChipFuente fuente={partido.fuente} />
      </div>
      <div
        className={`${estilos.equipo} ${estilos.visitante}`}
        style={{ borderRightColor: colorVisitante }}
      >
        <Bandera seleccion={visitante} />
        <div>
          <span className={estilos.sigla}>{sigla(visitante)}</span>
          <span className={estilos.nombre}>{nombreSeleccion(visitante)}</span>
        </div>
      </div>
    </section>
  )
}
