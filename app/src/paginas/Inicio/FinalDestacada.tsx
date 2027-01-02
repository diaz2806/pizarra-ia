import { Fragment, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'

import { api, type MetricaTramo, type Partido } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { fechaCorta } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import { useTorneo } from '../../useTorneo'
import { goleadores } from './cuadro'
import estilos from './FinalDestacada.module.css'
import JugadaDestacada from './JugadaDestacada'
import { minutoDeJuego } from '../../replay/juego'
import { nombreCorto } from '../../estilos/nombres'

// Medidas del SVG (unidades del viewBox).
const ANCHO = 300
const CENTRO = 40
const MEDIA = 36
const ALTO = 80

/** Dominio territorial por tramo, solo para mirar: sin alertas, sin replay y fuera del orden de lectura. */
function MiniMomentum({ partido, tramos }: { partido: Partido; tramos: MetricaTramo[] }) {
  const [colorLocal, colorVisitante] = coloresPartido(partido.local, partido.visitante)
  const nombres = [...new Set(tramos.map((fila) => fila.tramo))]
  const valor = (tramo: string, seleccion: string) =>
    tramos.find((fila) => fila.tramo === tramo && fila.seleccion === seleccion)?.field_tilt ?? null
  const ancho = ANCHO / Math.max(nombres.length, 1)
  const barra = ancho * 0.7
  const resumen = `Dominio territorial por tramo, ${sigla(partido.local)} arriba y ${sigla(partido.visitante)} abajo: ${nombres
    .map((tramo) => {
      const v = valor(tramo, partido.local)
      return `${tramo}' ${sigla(partido.local)} ${v === null ? 'sin dato' : `${Math.round(v)}%`}`
    })
    .join(', ')}`

  return (
    <svg className={estilos.momentum} viewBox={`0 0 ${ANCHO} ${ALTO}`} aria-hidden="true">
      <title>{resumen}</title>
      <line x1="0" x2={ANCHO} y1={CENTRO} y2={CENTRO} stroke="var(--linea)" strokeWidth="1" />
      {nombres.map((tramo, i) => {
        const x = i * ancho + (ancho - barra) / 2
        const vLocal = valor(tramo, partido.local)
        const vVisitante = valor(tramo, partido.visitante)
        const local = ((vLocal ?? 0) / 100) * MEDIA
        const visitante = ((vVisitante ?? 0) / 100) * MEDIA
        return (
          <g key={tramo}>
            {vLocal !== null && (
              <rect x={x} y={CENTRO - local} width={barra} height={local} rx="1.5" fill={colorLocal} />
            )}
            {vVisitante !== null && (
              <rect x={x} y={CENTRO} width={barra} height={visitante} rx="1.5" fill={colorVisitante} />
            )}
          </g>
        )
      })}
    </svg>
  )
}

/** Franja «Partido destacado»: la final, con sus goleadores y cómo se repartió el dominio. */
export default function FinalDestacada({ partido }: { partido: Partido }) {
  const { enlace } = useTorneo()
  const tiros = useConsulta(() => api.tiros(partido.id), `final-tiros:${partido.id}`)
  const metricas = useConsulta(() => api.metricas(partido.id), `final-metricas:${partido.id}`)
  const lados = [
    [partido.local, partido.goles_local],
    [partido.visitante, partido.goles_visitante],
  ] as const
  const goles = tiros.datos ? goleadores(tiros.datos.datos) : []
  // El último gol (sin la tanda), para verlo con los 22 si hay seguimiento.
  const ultimo = tiros.datos?.datos
    .filter((tiro) => tiro.es_gol && tiro.periodo < 5)
    .sort((a, b) => a.periodo - b.periodo || a.minuto - b.minuto || a.segundo - b.segundo)
    .at(-1)

  return (
    <section
      className={`panel ${estilos.final}`}
      aria-labelledby="final-destacada"
      style={
        {
          '--color-local': coloresPartido(partido.local, partido.visitante)[0],
          '--color-visitante': coloresPartido(partido.local, partido.visitante)[1],
        } as CSSProperties
      }
    >
      {/* El escenario: el césped en perspectiva, los focos y la luz de cada afición. */}
      <div className={estilos.escenario} aria-hidden="true">
        <div className={estilos.cesped} />
        <div className={estilos.foco} data-lado="izquierda" />
        <div className={estilos.foco} data-lado="derecha" />
      </div>
      <div className="con-fuente">
        <h2 id="final-destacada">
          Partido destacado
          <span className="sub">
            {partido.fase === 'Final' ? 'La final' : partido.fase} · {fechaCorta(partido.fecha)}
          </span>
        </h2>
        {metricas.datos && <ChipFuente fuente={metricas.datos.tramos.fuente} />}
      </div>

      <div className={estilos.cuerpo}>
        {/* Cada selección lleva debajo de su sigla sus goleadores: local a la izquierda, visitante a la derecha. */}
        <div className={estilos.marcador} role="group" aria-label={`${nombreSeleccion(partido.local)} ${partido.goles_local}, ${nombreSeleccion(partido.visitante)} ${partido.goles_visitante}`}>
          {lados.map(([seleccion, total], i) => {
            const suyos = goles.filter((gol) => gol.seleccion === seleccion)
            // Un gol en propia puerta no es un tiro: sale en el marcador pero no en los tiros.
            const propia = total - suyos.length
            const visitante = i === 1
            return (
              <Fragment key={seleccion}>
                {visitante && (
                  <span className={estilos.resultado}>
                    {partido.goles_local}–{partido.goles_visitante}
                  </span>
                )}
                <div className={`${estilos.lado} ${visitante ? estilos.visitante : ''}`}>
                  <span className={estilos.equipo}>
                    {visitante ? sigla(seleccion) : <Bandera seleccion={seleccion} />}
                    {visitante ? <Bandera seleccion={seleccion} /> : sigla(seleccion)}
                  </span>
                  {tiros.error ? (
                    <Hueco
                      estado="error"
                      texto={`No se han podido cargar los goleadores. ${tiros.error}.`}
                      alReintentar={tiros.reintentar}
                    />
                  ) : !tiros.datos ? (
                    <Hueco forma="filas" texto="Cargando los goleadores…" />
                  ) : (
                    <ul aria-label={`Goles de ${nombreSeleccion(seleccion)}`}>
                      {suyos.map((gol) => (
                        <li key={`${gol.jugador}-${gol.minuto}`}>
                          {nombreCorto(gol)} {minutoDeJuego({ ...gol, segundo: 0 })}
                        </li>
                      ))}
                      {propia > 0 && <li>{propia === 1 ? 'Gol en propia puerta' : `${propia} goles en propia puerta`}</li>}
                    </ul>
                  )}
                </div>
              </Fragment>
            )
          })}
        </div>

        <div className={estilos.dominio}>
          {metricas.error ? (
            <Hueco
              estado="error"
              texto={`No se ha podido cargar el dominio. ${metricas.error}.`}
              alReintentar={metricas.reintentar}
            />
          ) : !metricas.datos ? (
            <Hueco forma="barras" texto="Cargando el dominio…" />
          ) : (
            <MiniMomentum partido={partido} tramos={metricas.datos.tramos.datos} />
          )}
        </div>

        <Link to={enlace(`/partido/${partido.id}`)} className="boton-principal">
          Ver la final
        </Link>
      </div>
      {ultimo && (
        <JugadaDestacada
          partido={partido}
          gol={{
            periodo: ultimo.periodo,
            minuto: ultimo.minuto,
            segundo: ultimo.segundo,
            quien: nombreCorto({ jugador: ultimo.jugador ?? 'Sin nombre', apodo: ultimo.apodo ?? null }),
          }}
        />
      )}
    </section>
  )
}
