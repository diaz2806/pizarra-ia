import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { api, type Consulta, type Partido as DatosPartido } from '../../api'
import Campo from '../../componentes/Campo/Campo'
import CaraACara from '../../componentes/CaraACara/CaraACara'
import Hueco from '../../componentes/Hueco/Hueco'
import Fisico from '../../componentes/Fisico/Fisico'
import Jugadores from '../../componentes/Jugadores/Jugadores'
import Controles from '../../componentes/Marcador/Controles'
import Marcador from '../../componentes/Marcador/Marcador'
import MapaTiros from '../../componentes/MapaTiros/MapaTiros'
import ModoTele from '../../componentes/ModoTele/ModoTele'
import { useModoTele } from '../../componentes/ModoTele/useModoTele'
import Momentum from '../../componentes/Momentum/Momentum'
import NoEncontrada from '../NoEncontrada/NoEncontrada'
import SinConexion from '../SinConexion/SinConexion'
import Pregunta from '../../componentes/Pregunta/Pregunta'
import Vestuario from '../../componentes/Vestuario/Vestuario'
import { leerMinuto, leerPeriodo } from '../../replay/enlace'
import { useReplay } from '../../replay/useReplay'
import { nombreSeleccion } from '../../estilos/selecciones'
import { FASES } from '../../fechas'
import { useConsulta } from '../../useConsulta'
import { useTituloPagina } from '../../useTituloPagina'
import { useFijarTorneo, useTorneo } from '../../useTorneo'
import estilos from './Partido.module.css'

// En móvil se ve una cada vez; en pantallas mayores, todas.
const PESTANAS = ['Directo', 'Vestuario', 'Datos', 'Pregunta'] as const
type Pestana = (typeof PESTANAS)[number]
const PANELES: Record<Pestana, string> = {
  Directo: 'panel-campo panel-momentum',
  Vestuario: 'panel-vestuario',
  Datos: 'panel-datos panel-jugadores panel-tiros panel-fisico',
  Pregunta: 'panel-pregunta',
}

export default function Partido() {
  const id = Number(useParams().id)
  const { datos: partido, error, noEncontrado, sinConexion, reintentar } = useConsulta(
    () => api.partido(id),
    id,
  )

  const d = partido?.datos
  useTituloPagina(
    d
      ? `${FASES[d.fase] ?? d.fase} · ${nombreSeleccion(d.local)} ${d.goles_local}–${d.goles_visitante} ${nombreSeleccion(d.visitante)}`
      : 'Partido',
  )
  // El torneo del partido manda en la cabecera y en los enlaces, aunque falte `?torneo=`.
  useFijarTorneo(d?.origen)
  const { enlace } = useTorneo()

  if (noEncontrado) return <NoEncontrada detalle="Ese partido no está en los datos." />
  if (error && sinConexion)
    return (
      <SinConexion alReintentar={reintentar}>
        <Link to={enlace('/')}>Elegir otro partido</Link>
      </SinConexion>
    )
  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Partido</h1>
        <Hueco
          estado="error"
          texto={`No se ha podido cargar el partido. ${error}.`}
          alReintentar={reintentar}
        >
          <Link to={enlace('/')}>Elegir otro partido</Link>
        </Hueco>
      </main>
    )
  if (!partido)
    return (
      <main>
        <h1 className="solo-lectores">Partido</h1>
        <Hueco forma="campo" texto="Cargando el partido…" />
        <Hueco forma="barras" texto="Cargando quién mandó en cada tramo…" />
      </main>
    )

  // La clave reinicia el replay al cambiar de partido.
  return <Centro key={id} partido={partido} />
}

function Centro({ partido }: { partido: Consulta<DatosPartido> }) {
  const [pestana, setPestana] = useState<Pestana>('Directo')
  const replay = useReplay(partido.datos.id)
  const tele = useModoTele()
  // `?minuto=73` abre el replay en ese minuto (T903). Con HashRouter va dentro del hash.
  const [busqueda] = useSearchParams()
  const minutoPedido = leerMinuto(busqueda.get('minuto'))
  const periodoPedido = leerPeriodo(busqueda.get('periodo'))
  const { abrirEn } = replay
  useEffect(() => {
    if (minutoPedido !== undefined) abrirEn(minutoPedido, periodoPedido)
    // Solo cuando cambia el momento de la URL: `abrirEn` se recrea en cada render.
  }, [minutoPedido, periodoPedido])
  const {
    datos: metricas,
    error: errorMetricas,
    reintentar,
  } = useConsulta(() => api.metricas(partido.datos.id), partido.datos.id)
  // Cada zona espera con la forma de lo suyo: barras en el Momentum, filas en el Cara a cara.
  const huecoMetricas = (forma: 'barras' | 'filas') =>
    errorMetricas ? (
      <Hueco
        estado="error"
        texto={`No se han podido cargar las métricas. ${errorMetricas}.`}
        alReintentar={reintentar}
      />
    ) : (
      <Hueco forma={forma} texto="Cargando las métricas…" />
    )

  const zona = (nombre: string, de: Pestana, panel = true) =>
    `${panel ? 'panel ' : ''}${nombre} ${pestana === de ? '' : estilos.oculta}`
  // Cada panel enlaza con su pestaña; Directo tiene dos (campo y momentum).
  const panelDe = (id: string, de: Pestana) => ({
    id: `panel-${id}`,
    role: 'tabpanel' as const,
    'aria-labelledby': `pestana-${de}`,
  })

  const botones = useRef<Record<string, HTMLButtonElement | null>>({})
  // Flechas, Inicio y Fin: la pestaña activa es la única en el orden de tabulación.
  const alTeclear = (evento: KeyboardEvent, i: number) => {
    const ultimo = PESTANAS.length - 1
    const destino =
      evento.key === 'ArrowRight'
        ? (i + 1) % PESTANAS.length
        : evento.key === 'ArrowLeft'
          ? (i + ultimo) % PESTANAS.length
          : evento.key === 'Home'
            ? 0
            : evento.key === 'End'
              ? ultimo
              : -1
    if (destino < 0) return
    evento.preventDefault()
    const nombre = PESTANAS[destino]!
    setPestana(nombre)
    botones.current[nombre]?.focus()
  }

  // Modo televisión (T1003): sustituye a la página mientras dure (así solo hay unos controles).
  if (tele.activo) return <ModoTele partido={partido} replay={replay} alSalir={tele.salir} />

  return (
    <>
      <Marcador partido={partido} replay={replay} abreEnReplay={minutoPedido !== undefined} />
      {partido.datos.origen === 'subido' && (
        <p className={estilos.subido} data-subido>
          Partido subido por ti
        </p>
      )}

      <main className={estilos.rejilla}>
        {/* T1804: los controles comparten columna y ancho con el campo. */}
        <div className={estilos.controles}>
          <Controles replay={replay} alPantallaCompleta={tele.entrar} />
        </div>
        <section className={zona(estilos.campo!, 'Directo')} {...panelDe('campo', 'Directo')}>
          <Campo partido={partido.datos} replay={replay} />
        </section>
        <section
          className={zona(estilos.momentum!, 'Directo')}
          {...panelDe('momentum', 'Directo')}
        >
          {metricas ? (
            <Momentum partido={partido.datos} tramos={metricas.tramos} replay={replay} />
          ) : (
            <>
              <h2>Quién mandó en cada tramo</h2>
              {huecoMetricas('barras')}
            </>
          )}
        </section>
        <div
          className={zona(estilos.vestuario!, 'Vestuario', false)}
          {...panelDe('vestuario', 'Vestuario')}
        >
          <Vestuario partidoId={partido.datos.id} replay={replay} className="panel" />
        </div>
        <section className={zona(estilos.caraACara!, 'Datos')} {...panelDe('datos', 'Datos')}>
          {metricas ? (
            <CaraACara partido={partido.datos} metricas={metricas} />
          ) : (
            <>
              <h2>Cara a cara</h2>
              {huecoMetricas('filas')}
            </>
          )}
          <Link to={`/partido/${partido.datos.id}/informe`} className={estilos.informe}>
            Leer el informe del partido
          </Link>
        </section>
        <section
          className={zona(estilos.jugadores!, 'Datos')}
          {...panelDe('jugadores', 'Datos')}
        >
          <Jugadores partido={partido.datos} />
        </section>
        <section className={zona(estilos.tiros!, 'Datos')} {...panelDe('tiros', 'Datos')}>
          <MapaTiros partido={partido.datos} />
        </section>
        <Fisico partido={partido.datos} className={zona(estilos.fisico!, 'Datos')} {...panelDe('fisico', 'Datos')} />
        <section
          className={zona(estilos.pregunta!, 'Pregunta')}
          {...panelDe('pregunta', 'Pregunta')}
        >
          <Pregunta partido={partido.datos} />
        </section>
      </main>

      <nav aria-label="Secciones de la pantalla">
        <div className={estilos.pestanas} role="tablist" aria-label="Secciones">
          {PESTANAS.map((nombre, i) => (
            <button
              key={nombre}
              ref={(el) => {
                botones.current[nombre] = el
              }}
              id={`pestana-${nombre}`}
              type="button"
              role="tab"
              aria-selected={pestana === nombre}
              aria-controls={PANELES[nombre]}
              tabIndex={pestana === nombre ? 0 : -1}
              onClick={() => setPestana(nombre)}
              onKeyDown={(evento) => alTeclear(evento, i)}
            >
              {nombre}
            </button>
          ))}
        </div>
      </nav>
    </>
  )
}
