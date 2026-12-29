import { Trophy } from 'lucide-react'
import { useState, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'

import { api, type Partido } from '../../api'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import Pregunta from '../../componentes/Pregunta/Pregunta'
import { datosSeleccion, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import ListaSelecciones from '../Seleccion/ListaSelecciones'
import { caminoDe, caminoHasta, campeona, montarCuadro, type Cruce } from './cuadro'
import DatoTorneo from './DatoTorneo'
import FinalDestacada from './FinalDestacada'
import SelectorTorneo from '../../componentes/SelectorTorneo/SelectorTorneo'
import { useTituloPagina } from '../../useTituloPagina'
import { useTorneo } from '../../useTorneo'
import estilos from './Inicio.module.css'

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
  const { enlace } = useTorneo()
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
      to={enlace(`/partido/${partido.id}`)}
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
  const { enlace } = useTorneo()
  return (
    <li>
      <Link
        to={enlace(`/partido/${partido.id}`)}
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
  const { torneo } = useTorneo()
  const { datos: consulta, error, reintentar } = useConsulta(
    () => api.partidos(torneo.origen),
    `partidos:${torneo.origen}`,
  )
  // Cruce del cuadro sobre el que está el ratón o el foco.
  const [resaltado, setResaltado] = useState<number | null>(null)

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Elige un partido</h1>
        <SelectorTorneo />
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
        <SelectorTorneo />
        <Hueco forma="tarjetas" texto="Cargando los partidos…" />
      </main>
    )

  const partidos = consulta.datos
  if (partidos.length === 0)
    return (
      <main>
        <h1 className="solo-lectores">Elige un partido</h1>
        <SelectorTorneo />
        <Hueco estado="vacio" texto="Todavía no hay partidos cargados." />
      </main>
    )
  const rondas = torneo.rondas
  const cuadro = montarCuadro(partidos, rondas)
  const grupos = partidos.filter((partido) => partido.fase === 'Group Stage')
  const final = partidos.find((partido) => partido.fase === 'Final')
  const tercerPuesto = partidos.find((partido) => partido.fase === torneo.tercerPuesto)
  const campeon = campeona(cuadro)
  const caminoCampeon = campeon ? caminoDe(cuadro, campeon) : new Set<number>()
  const iluminados = resaltado === null ? new Set<number>() : caminoHasta(cuadro, resaltado)

  return (
    <main>
      <div className={estilos.titulo}>
        <div>
          <h1>Elige un partido</h1>
          <p className="sub">
            {partidos.length === 1 ? 'El partido' : `Los ${partidos.length} partidos`} {torneo.delTorneo}.
          </p>
        </div>
        <ChipFuente fuente={consulta.fuente} />
      </div>

      <SelectorTorneo />

      <DatoTorneo />

      {final && <FinalDestacada partido={final} />}

      <section
        className={`panel ${estilos.cuadro}`}
        aria-label="Cuadro de eliminatorias"
        style={{ '--rondas': rondas.length } as CSSProperties}
      >
        {rondas.map(({ fase, titulo }, i) => (
          <div key={fase} className={estilos.ronda}>
            <h2>{titulo}</h2>
            {cuadro[i]!.length === 0 && <p className={estilos.sinCruces}>Aún no hay partidos de esta ronda.</p>}
            <ol>
              {cuadro[i]!.map((cruce) => (
                <li
                  key={cruce.partido.id}
                  className={
                    caminoCampeon.has(cruce.partido.id) && i < rondas.length - 1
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
        {/* Fuera de la columna de la Final (debajo de ella): si no, la Final deja de quedar a la
            altura media de las semifinales y el conector no llega a ella. */}
        {tercerPuesto && (
          <div className={`${estilos.ronda} ${estilos.tercerPuesto}`}>
            <h2>Tercer puesto</h2>
            <ol className={estilos.aparte}>
              <li>
                <CruceCuadro
                  cruce={{
                    partido: tercerPuesto,
                    ganadora:
                      tercerPuesto.goles_local === tercerPuesto.goles_visitante
                        ? undefined
                        : tercerPuesto.goles_local > tercerPuesto.goles_visitante
                          ? tercerPuesto.local
                          : tercerPuesto.visitante,
                  }}
                  resaltado={{ camino: false, iluminado: false, trofeo: false, alResaltar: () => {} }}
                />
              </li>
            </ol>
          </div>
        )}
      </section>

      {torneo.grupos.length > 0 && (
      <section
        className={estilos.grupos}
        aria-label="Fase de grupos"
        style={{ '--columnas-grupos': torneo.grupos.length === 4 ? 2 : 3 } as CSSProperties}
      >
        {torneo.grupos.map((grupo) => (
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
      )}

      <section className={`panel ${estilos.pregunta}`} aria-label="Pregunta al Analista sobre el torneo">
        <Pregunta propuestasTorneo={torneo.propuestas} />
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
