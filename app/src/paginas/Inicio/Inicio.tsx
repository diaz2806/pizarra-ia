import { Trophy } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { api, type Partido } from '../../api'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import Pregunta from '../../componentes/Pregunta/Pregunta'
import { datosSeleccion, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import ListaSelecciones from '../Seleccion/ListaSelecciones'
import { caminoDe, caminoHasta, campeona, montarCuadro, RONDAS, type Cruce } from './cuadro'
import DatoTorneo from './DatoTorneo'
import FinalDestacada from './FinalDestacada'
import { useTituloPagina } from '../../useTituloPagina'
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

interface Resaltado {
  /** El cruce está en el camino de la campeona. */
  camino: boolean
  /** Se ilumina porque se pasa (o se enfoca) por un cruce al que llevan sus selecciones. */
  iluminado: boolean
  trofeo: boolean
  alResaltar: (id: number | null) => void
}

function CruceCuadro({
  cruce: { partido, ganadora },
  resaltado: { camino, iluminado, trofeo, alResaltar },
}: {
  cruce: Cruce
  resaltado: Resaltado
}) {
  // Empate en una eliminatoria: quien pasa lo hizo en los penaltis.
  const porPenaltis = partido.goles_local === partido.goles_visitante ? ganadora : undefined
  const lineas = [
    [partido.local, partido.goles_local],
    [partido.visitante, partido.goles_visitante],
  ] as const
  const clases = [
    estilos.cruce,
    camino && estilos.camino,
    iluminado && estilos.iluminado,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <Link
      to={`/partido/${partido.id}`}
      className={clases}
      onMouseEnter={() => alResaltar(partido.id)}
      onMouseLeave={() => alResaltar(null)}
      onFocus={() => alResaltar(partido.id)}
      onBlur={() => alResaltar(null)}
    >
      <span className="solo-lectores">
        {descripcion(partido) +
          (porPenaltis ? `, pasa ${nombreSeleccion(porPenaltis)} en los penaltis` : '')}
      </span>
      {lineas.map(([seleccion, goles]) => (
        <span
          key={seleccion}
          aria-hidden="true"
          className={seleccion === ganadora ? estilos.ganadora : estilos.eliminada}
        >
          <Punto seleccion={seleccion} />
          <span className={estilos.sigla}>{sigla(seleccion)}</span>
          <span className={estilos.goles}>{goles}</span>
          {trofeo && seleccion === ganadora && (
            <Trophy className={estilos.trofeo} size={16} aria-hidden="true" />
          )}
        </span>
      ))}
      <small aria-hidden="true">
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
      >
        <span className="solo-lectores">{descripcion(partido)}</span>
        <span className={estilos.fecha} aria-hidden="true">
          {fechaCorta(partido.fecha)}
        </span>
        <span className={estilos.local} aria-hidden="true">
          {sigla(partido.local)}
          <Punto seleccion={partido.local} />
        </span>
        <span className={estilos.marcador} aria-hidden="true">
          {partido.goles_local}–{partido.goles_visitante}
        </span>
        <span className={estilos.visitante} aria-hidden="true">
          <Punto seleccion={partido.visitante} />
          {sigla(partido.visitante)}
        </span>
      </Link>
    </li>
  )
}

export default function Inicio() {
  useTituloPagina('Inicio')
  const { datos: consulta, error, reintentar } = useConsulta(() => api.partidos(), 'partidos')
  // Cruce del cuadro sobre el que está el ratón o el foco.
  const [resaltado, setResaltado] = useState<number | null>(null)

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
        <Hueco forma="tarjetas" texto="Cargando los partidos…" />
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
  const final = partidos.find((partido) => partido.fase === 'Final')
  const campeon = campeona(cuadro)
  const caminoCampeon = campeon ? caminoDe(cuadro, campeon) : new Set<number>()
  const iluminados = resaltado === null ? new Set<number>() : caminoHasta(cuadro, resaltado)

  return (
    <main>
      <div className={estilos.titulo}>
        <div>
          <h1>Elige un partido</h1>
          <p className="sub">
            {partidos.length === 1 ? 'El partido' : `Los ${partidos.length} partidos`} de la Euro 2024.
          </p>
        </div>
        <ChipFuente fuente={consulta.fuente} />
      </div>

      <DatoTorneo />

      {final && <FinalDestacada partido={final} />}

      <section className={`panel ${estilos.cuadro}`} aria-label="Cuadro de eliminatorias">
        {RONDAS.map(({ fase, titulo }, i) => (
          <div key={fase} className={estilos.ronda}>
            <h2>{titulo}</h2>
            <ol>
              {cuadro[i]!.map((cruce) => (
                <li
                  key={cruce.partido.id}
                  className={
                    caminoCampeon.has(cruce.partido.id) && i < RONDAS.length - 1
                      ? estilos.conecta
                      : undefined
                  }
                >
                  <CruceCuadro
                    cruce={cruce}
                    resaltado={{
                      camino: caminoCampeon.has(cruce.partido.id),
                      iluminado: iluminados.has(cruce.partido.id),
                      trofeo: fase === 'Final',
                      alResaltar: setResaltado,
                    }}
                  />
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

      <Link to="/como-funciona" className={estilos.comoFunciona}>
        Cómo funciona TacticFox: los datos, los agentes y una pregunta de punta a punta
      </Link>
      <Link to="/mi-partido" className={estilos.comoFunciona}>
        Analiza tu partido
      </Link>

      <ListaSelecciones />
    </main>
  )
}
