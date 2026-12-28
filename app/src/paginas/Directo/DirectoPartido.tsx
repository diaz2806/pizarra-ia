import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import {
  api,
  modoDemo,
  type Alerta,
  type EstadisticasDirecto,
  type EstadoDirecto,
  type PartidoDirecto,
  type Respuesta,
} from '../../api'
import Camiseta from '../../componentes/Camiseta/Camiseta'
import Bandera from '../../componentes/Bandera/Bandera'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import Pregunta from '../../componentes/Pregunta/Pregunta'
import Sello from '../../componentes/Vestuario/Sello'
import { tituloAlerta } from '../../componentes/Vestuario/titulo'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { FASES, fechaLarga } from '../../fechas'
import { minutoDeJuego } from '../../replay/juego'
import { claveDeAlerta, explicacionDe } from '../../replay/clave'
import { useConsulta } from '../../useConsulta'
import { useTituloPagina } from '../../useTituloPagina'
import NoEncontrada from '../NoEncontrada/NoEncontrada'
import SinConexion from '../SinConexion/SinConexion'
import { SoloEnLocal } from './SoloEnLocal'
import { cifraDe, enJuego, esFinal, FILAS, textoDeEstado } from './estado'
import estilos from './Directo.module.css'

/** Cada cuánto se vuelve a leer el marcador (el flujo trae el minuto, no los goles). */
const REFRESCO_MARCADOR_MS = 20_000

const cifra = (valor: number | null, unidad: string) => (valor === null ? '–' : `${valor}${unidad}`)

/** `/directo/:id`: marcador con minuto, alertas, explicaciones, estadísticas y chat. */
export default function DirectoPartido() {
  const id = Number(useParams().id)
  const { datos, error, sinConexion, reintentar } = useConsulta(() => api.directo(), `directo:${id}`)
  const partido = datos?.datos.find((candidato) => candidato.id === id)

  useTituloPagina(
    partido
      ? `En directo · ${nombreSeleccion(partido.local)} ${partido.goles_local}–${partido.goles_visitante} ${nombreSeleccion(partido.visitante)}`
      : 'En directo',
  )

  if (modoDemo)
    return (
      <main className={estilos.pagina}>
        <h1>En directo</h1>
        <SoloEnLocal />
      </main>
    )
  if (error && sinConexion)
    return (
      <SinConexion alReintentar={reintentar}>
        <Link to="/directo">Volver a los directos</Link>
      </SinConexion>
    )
  if (error)
    return (
      <main className={estilos.pagina}>
        <h1>En directo</h1>
        <Hueco estado="error" texto={`No se ha podido cargar el directo. ${error}.`} alReintentar={reintentar}>
          <Link to="/directo">Volver a los directos</Link>
        </Hueco>
      </main>
    )
  if (!datos)
    return (
      <main className={estilos.pagina}>
        <h1 className="solo-lectores">En directo</h1>
        <Hueco forma="reloj" texto="Cargando el directo…" />
        <Hueco forma="filas" texto="Cargando las estadísticas…" />
      </main>
    )
  if (!partido) return <NoEncontrada detalle="Ese directo no está grabado." />
  return <Seguimiento key={id} inicial={partido} fuente={datos.fuente} />
}

function Seguimiento({
  inicial,
  fuente,
}: {
  inicial: PartidoDirecto
  fuente: { tabla: string; filtros: Record<string, string | number> }
}) {
  const { id, local, visitante } = inicial
  const [partido, setPartido] = useState(inicial)
  const [estado, setEstado] = useState<EstadoDirecto>({ estado: inicial.estado, minuto: inicial.minuto })
  const [lectura, setLectura] = useState<EstadisticasDirecto>()
  const [alertas, setAlertas] = useState<Alerta[]>([])
  const [explicaciones, setExplicaciones] = useState<Record<string, Respuesta>>({})
  const [cierre, setCierre] = useState<'abierto' | 'terminado' | 'cortado'>('abierto')
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    setCierre('abierto')
    return api.flujoDirecto(id, {
      alEstado: setEstado,
      alEstadisticas: setLectura,
      // Una alerta puede llegar repetida si el flujo se reabre: se ignora la ya vista.
      alAlerta: (alerta) =>
        setAlertas((previas) =>
          previas.some((previa) => claveDeAlerta(previa) === claveDeAlerta(alerta)) ? previas : [...previas, alerta],
        ),
      alExplicacion: ({ alerta, respuesta }) =>
        setExplicaciones((previas) => ({ ...previas, [claveDeAlerta(alerta)]: respuesta })),
      alCerrar: (completo) => setCierre(completo ? 'terminado' : 'cortado'),
    })
  }, [id, intento])

  // El flujo trae el estado y el minuto; el marcador sale de la lista.
  useEffect(() => {
    const leer = () =>
      void api.directo().then(
        (respuesta) => {
          const nuevo = respuesta.datos.find((candidato) => candidato.id === id)
          if (nuevo) setPartido(nuevo)
        },
        () => undefined,
      )
    // Al terminar el flujo, una última lectura deja el marcador final.
    if (cierre === 'terminado') leer()
    if (cierre !== 'abierto') return
    const espera = window.setInterval(leer, REFRESCO_MARCADOR_MS)
    return () => window.clearInterval(espera)
  }, [id, cierre])

  const vivo = enJuego(estado.estado) && cierre === 'abierto'
  const [colorLocal, colorVisitante] = coloresPartido(local, visitante)
  const ordenadas = [...alertas].reverse()
  // Para el lector de pantalla: «minuto 63» en vez de «63'»; los estados («Descanso»…) tal cual.
  const reloj = textoDeEstado(estado.estado, estado.minuto)
  const relojDicho = reloj.endsWith("'") ? `minuto ${reloj.slice(0, -1)}` : reloj

  return (
    <>
      <section className={estilos.marcador} aria-label="Marcador">
        <h1 className="solo-lectores">
          En directo: {nombreSeleccion(local)} {partido.goles_local}, {nombreSeleccion(visitante)}{' '}
          {partido.goles_visitante}. {textoDeEstado(estado.estado, estado.minuto)}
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
            <span key={`l${partido.goles_local}`} className={estilos.giro}>
              {partido.goles_local}
            </span>
            <span className={estilos.guion}>–</span>
            <span key={`v${partido.goles_visitante}`} className={estilos.giro}>
              {partido.goles_visitante}
            </span>
          </div>
          <p className={estilos.reloj}>
            {vivo && <span className={estilos.vivo} aria-hidden="true" />}
            {textoDeEstado(estado.estado, estado.minuto)}
          </p>
          <div className={estilos.pie}>
            <p className={estilos.contexto}>
              {cierre === 'terminado' && esFinal(estado.estado) ? (
                <Link to={`/partido/${id}`}>Ver el replay del partido</Link>
              ) : cierre === 'cortado' ? (
                'Se ha perdido la conexión con el directo'
              ) : (
                `${FASES[partido.fase] ?? partido.fase}, ${fechaLarga(partido.fecha)}`
              )}
            </p>
            <ChipFuente fuente={fuente} />
          </div>
        </div>
        <div className={`${estilos.equipo} ${estilos.visitante}`} style={{ borderRightColor: colorVisitante }}>
          <Bandera seleccion={visitante} />
          <div>
            <span className={estilos.sigla}>{sigla(visitante)}</span>
            <span className={estilos.nombre}>{nombreSeleccion(visitante)}</span>
          </div>
        </div>
      </section>

      {/* Siempre montada (si no, el primer cambio no se anuncia): marcador y minuto al cambiar. */}
      <p className="solo-lectores" aria-live="polite" aria-atomic="true">
        {nombreSeleccion(local)} {partido.goles_local}, {nombreSeleccion(visitante)} {partido.goles_visitante},{' '}
        {relojDicho}
      </p>

      <p className={estilos.aviso}>En directo no hay posiciones: solo eventos y estadísticas.</p>
      {cierre === 'cortado' && (
        <Hueco
          estado="error"
          texto="Se ha cortado el flujo del directo."
          detalle="Comprueba que el servidor y «scripts/directo.py» siguen en marcha."
          alReintentar={() => setIntento((veces) => veces + 1)}
        />
      )}

      <main className={estilos.rejilla}>
        <section className={`panel ${estilos.alertas}`} aria-label="Alertas">
          <div className="con-fuente">
            <h2>
              Alertas
              <span className="sub">{alertas.length === 1 ? '1 alerta' : `${alertas.length} alertas`}</span>
            </h2>
            <ChipFuente fuente={{ tabla: 'gold.evento, gold.estadistica_directo', filtros: { partido_id: id } }} />
          </div>
          {ordenadas.length === 0 && (
            <p className={estilos.ayuda}>
              Aún no hay alertas. El Observador avisará aquí de goles, expulsiones, rachas de tiros y asedios, y el
              Analista las explicará cuando el Crítico verifique sus cifras.
            </p>
          )}
          {/* La lista está siempre (aunque vacía) para que el lector anuncie también la primera alerta. */}
          <ol className={estilos.feed} aria-live="polite" aria-relevant="additions">
            {ordenadas.map((alerta) => {
              const explicacion = explicacionDe(explicaciones, alerta)
              return (
                <li key={claveDeAlerta(alerta)} className={estilos.alerta}>
                  <div className={estilos.cab}>
                    <span className={estilos.tarjeta} aria-hidden="true" />
                    <span className={estilos.minuto}>
                      {minutoDeJuego({ periodo: alerta.periodo ?? 1, minuto: alerta.minuto, segundo: alerta.segundo })}
                    </span>
                    <div>
                      <h3>{tituloAlerta(alerta)}</h3>
                      <p className={estilos.firma}>
                        <span aria-hidden="true">
                          <Camiseta agente="observador" tamano={20} />
                        </span>
                        Observador
                      </p>
                    </div>
                  </div>
                  {explicacion ? (
                    <div className={estilos.explicacion}>
                      <p className={estilos.quien}>
                        <Camiseta agente="analista" estado={explicacion.verificada ? 'contento' : 'duda'} />
                        Analista
                      </p>
                      <p className={estilos.lectura}>{explicacion.texto}</p>
                      <Sello respuesta={explicacion} />
                    </div>
                  ) : (
                    <p className={estilos.escribiendo}>
                      <Camiseta agente="analista" estado="trabajando" />
                      El Analista prepara la explicación…
                    </p>
                  )}
                </li>
              )
            })}
          </ol>
        </section>

        <section className={`panel ${estilos.estadisticas}`} aria-label="Estadísticas">
          <div className="con-fuente">
            <h2>Estadísticas</h2>
            <ChipFuente fuente={{ tabla: 'gold.estadistica_directo', filtros: { partido_id: id } }} />
          </div>
          {lectura ? (
            <table className={estilos.tabla}>
              <caption className="solo-lectores">Totales de cada equipo hasta el minuto {lectura.minuto}</caption>
              <thead>
                <tr>
                  <th scope="col">
                    <span className="solo-lectores">Equipo </span>
                    {sigla(local)}
                  </th>
                  <th scope="col" className={estilos.centrado}>
                    <span className="solo-lectores">Estadística</span>
                  </th>
                  <th scope="col">
                    <span className="solo-lectores">Equipo </span>
                    {sigla(visitante)}
                  </th>
                </tr>
              </thead>
              <tbody>
                {FILAS.map(({ clave, titulo, unidad }) => {
                  const [a, b] = [cifraDe(lectura, local, clave), cifraDe(lectura, visitante, clave)]
                  const total = (a ?? 0) + (b ?? 0)
                  return (
                    <tr key={clave}>
                      <td className={(a ?? 0) >= (b ?? 0) ? estilos.mayor : undefined}>{cifra(a, unidad)}</td>
                      <th scope="row" className={estilos.centrado}>
                        {titulo}
                        <span className={estilos.barra} aria-hidden="true">
                          <i style={{ width: `${total ? ((a ?? 0) / total) * 100 : 50}%`, background: colorLocal }} />
                          <i style={{ width: `${total ? ((b ?? 0) / total) * 100 : 50}%`, background: colorVisitante }} />
                        </span>
                      </th>
                      <td className={`${estilos.derecha} ${(b ?? 0) >= (a ?? 0) ? estilos.mayor : ''}`}>
                        {cifra(b, unidad)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          ) : (
            <Hueco forma="filas" texto="Esperando la primera lectura de estadísticas…" />
          )}
          <p className={estilos.ayuda}>Se actualiza con cada lectura de API-Football.</p>
        </section>

        <section className={`panel ${estilos.pregunta}`} aria-label="Pregunta">
          <Pregunta partido={partido} />
        </section>
      </main>
    </>
  )
}
