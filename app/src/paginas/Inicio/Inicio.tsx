import { Link } from 'react-router-dom'

import { api, type Partido } from '../../api'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import Pregunta from '../../componentes/Pregunta/Pregunta'
import { datosSeleccion, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import ListaSelecciones from '../Seleccion/ListaSelecciones'
import { montarCuadro, RONDAS, type Cruce } from './cuadro'
import estilos from './Inicio.module.css'

const GRUPOS = ['A', 'B', 'C', 'D', 'E', 'F'] as const

const descripcion = ({ local, visitante, goles_local, goles_visitante, fecha }: Partido) =>
  `${nombreSeleccion(local)} ${goles_local}, ${nombreSeleccion(visitante)} ${goles_visitante}, ${fechaCorta(fecha)}`

function Punto({ seleccion }: { seleccion: string }) {
  return (
    <i
      className={estilos.punto}
      style={{ background: datosSeleccion(seleccion)?.color }}
      aria-hidden="true"
    />
  )
}

function CruceCuadro({ cruce: { partido, ganadora } }: { cruce: Cruce }) {
  // Empate en una eliminatoria: quien pasa lo hizo en los penaltis.
  const porPenaltis = partido.goles_local === partido.goles_visitante ? ganadora : undefined
  const lineas = [
    [partido.local, partido.goles_local],
    [partido.visitante, partido.goles_visitante],
  ] as const

  return (
    <Link
      to={`/partido/${partido.id}`}
      className={estilos.cruce}
      aria-label={
        descripcion(partido) +
        (porPenaltis ? `, pasa ${nombreSeleccion(porPenaltis)} en los penaltis` : '')
      }
    >
      {lineas.map(([seleccion, goles]) => (
        <span
          key={seleccion}
          className={seleccion === ganadora ? estilos.ganadora : estilos.eliminada}
        >
          <Punto seleccion={seleccion} />
          <span className={estilos.sigla}>{sigla(seleccion)}</span>
          <span className={estilos.goles}>{goles}</span>
        </span>
      ))}
      <small>
        {fechaCorta(partido.fecha)}
        {porPenaltis && `, pasa ${sigla(porPenaltis)} en los penaltis`}
      </small>
    </Link>
  )
}

function FilaGrupo({ partido }: { partido: Partido }) {
  return (
    <li>
      <Link
        to={`/partido/${partido.id}`}
        className={estilos.fila}
        aria-label={descripcion(partido)}
      >
        <span className={estilos.fecha}>{fechaCorta(partido.fecha)}</span>
        <span className={estilos.local}>
          {sigla(partido.local)}
          <Punto seleccion={partido.local} />
        </span>
        <span className={estilos.marcador}>
          {partido.goles_local}–{partido.goles_visitante}
        </span>
        <span className={estilos.visitante}>
          <Punto seleccion={partido.visitante} />
          {sigla(partido.visitante)}
        </span>
      </Link>
    </li>
  )
}

export default function Inicio() {
  const { datos: consulta, error, reintentar } = useConsulta(() => api.partidos(), 'partidos')

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Elige un partido</h1>
        <Hueco
          estado="error"
          texto={`No se han podido cargar los partidos. ${error}.`}
          alReintentar={reintentar}
        />
      </main>
    )
  if (!consulta)
    return (
      <main>
        <h1 className="solo-lectores">Elige un partido</h1>
        <Hueco texto="Cargando los partidos…" />
      </main>
    )

  const partidos = consulta.datos
  if (partidos.length === 0)
    return (
      <main>
        <h1 className="solo-lectores">Elige un partido</h1>
        <Hueco estado="vacio" texto="Todavía no hay partidos cargados." />
      </main>
    )
  const cuadro = montarCuadro(partidos)
  const grupos = partidos.filter((partido) => partido.fase === 'Group Stage')

  return (
    <main>
      <div className={estilos.titulo}>
        <div>
          <h1>Elige un partido</h1>
          <p className="sub">Los {partidos.length} partidos de la Euro 2024.</p>
        </div>
        <ChipFuente fuente={consulta.fuente} />
      </div>

      <section className={`panel ${estilos.cuadro}`} aria-label="Cuadro de eliminatorias">
        {RONDAS.map(({ fase, titulo }, i) => (
          <div key={fase} className={estilos.ronda}>
            <h2>{titulo}</h2>
            <ol>
              {cuadro[i]!.map((cruce) => (
                <li key={cruce.partido.id}>
                  <CruceCuadro cruce={cruce} />
                </li>
              ))}
            </ol>
          </div>
        ))}
      </section>

      <section className={estilos.grupos} aria-label="Fase de grupos">
        {GRUPOS.map((grupo) => (
          <div key={grupo} className="panel">
            <h2>Grupo {grupo}</h2>
            <ul>
              {grupos
                .filter((partido) => datosSeleccion(partido.local)?.grupo === grupo)
                .map((partido) => (
                  <FilaGrupo key={partido.id} partido={partido} />
                ))}
            </ul>
          </div>
        ))}
      </section>

      <section className={`panel ${estilos.pregunta}`} aria-label="Pregunta al Analista sobre el torneo">
        <Pregunta />
      </section>

      <ListaSelecciones />
    </main>
  )
}
