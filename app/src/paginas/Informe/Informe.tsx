import { Crosshair, Download, Goal, Printer, Shuffle, Square, TrendingUp, type LucideIcon } from 'lucide-react'
import { useState, type CSSProperties } from 'react'
import { Link, useParams } from 'react-router-dom'

import { api, type Alerta, type InformeDatos, type XtDeJugador } from '../../api'
import Bandera from '../../componentes/Bandera/Bandera'
import CamisetaJugador from '../../componentes/Camiseta/CamisetaJugador'
import CaraACara from '../../componentes/CaraACara/CaraACara'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import Hueco from '../../componentes/Hueco/Hueco'
import { apellido } from '../../componentes/Jugadores/Jugadores'
import Momentum from '../../componentes/Momentum/Momentum'
import Volver from '../../componentes/Volver/Volver'
import { tituloAlerta } from '../../componentes/Vestuario/titulo'
import { coloresPartido, nombreSeleccion, sigla } from '../../estilos/selecciones'
import { FASES, fechaLarga } from '../../fechas'
import { consultaDelMomento, minutoDeEnlace } from '../../replay/enlace'
import { minutoDeJuego } from '../../replay/juego'
import { useConsulta } from '../../useConsulta'
import { useTituloPagina } from '../../useTituloPagina'
import { useFijarTorneo } from '../../useTorneo'
import estilos from './Informe.module.css'

/** Un icono por tipo de alerta del Observador; las que no conoce llevan el del balón en juego. */
const ICONOS: Record<string, { icono: LucideIcon; nombre: string }> = {
  gol: { icono: Goal, nombre: 'Gol' },
  ocasion: { icono: Crosshair, nombre: 'Ocasión' },
  expulsion: { icono: Square, nombre: 'Expulsión' },
  cambio_sistema: { icono: Shuffle, nombre: 'Cambio de sistema' },
  amenaza_sostenida: { icono: TrendingUp, nombre: 'Amenaza sostenida' },
}
const GENERICO = { icono: Crosshair, nombre: 'Alerta' }

const decimal = (n: number) =>
  n.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/** Empieza una descarga del texto como fichero; no hay servidor de por medio. */
function descargar(nombre: string, contenido: string) {
  const url = URL.createObjectURL(new Blob([contenido], { type: 'text/markdown;charset=utf-8' }))
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombre
  document.body.append(enlace)
  enlace.click()
  enlace.remove()
  URL.revokeObjectURL(url)
}

/** El informe del partido en tarjetas: todas las cifras vienen de la API, con su fuente. */
export default function Informe() {
  const id = Number(useParams().id)
  const { datos, error, reintentar } = useConsulta(() => api.informeDatos(id), id)
  const p = datos?.partido.datos
  useFijarTorneo(p?.origen)
  useTituloPagina(
    p
      ? `Informe · ${nombreSeleccion(p.local)} ${p.goles_local}–${p.goles_visitante} ${nombreSeleccion(p.visitante)}`
      : 'Informe',
  )

  if (error)
    return (
      <main>
        <h1 className="solo-lectores">Informe</h1>
        <Hueco
          estado="error"
          texto={`No se ha podido cargar el informe. ${error}.`}
          alReintentar={reintentar}
        >
          <Volver a={`/partido/${id}`}>Volver al partido</Volver>
        </Hueco>
      </main>
    )
  if (datos === undefined)
    return (
      <main>
        <h1 className="solo-lectores">Informe</h1>
        <Hueco forma="filas" texto="Preparando el informe del partido…" />
      </main>
    )
  if (datos === null)
    return (
      <main>
        <h1 className="solo-lectores">Informe</h1>
        <Hueco estado="vacio" texto="Este partido todavía no tiene informe.">
          <Volver a={`/partido/${id}`}>Volver al partido</Volver>
        </Hueco>
      </main>
    )

  return <Tarjetas id={id} datos={datos} />
}

function Tarjetas({ id, datos }: { id: number; datos: InformeDatos }) {
  const partido = datos.partido.datos
  const [colorLocal, colorVisitante] = coloresPartido(partido.local, partido.visitante)
  const [descarga, setDescarga] = useState<'listo' | 'generando' | 'vacio'>('listo')

  // El Markdown guardado o, si aún no hay, el que genera `/informe` al pedirlo (con el
  // modelo local puede tardar minutos: solo ocurre cuando la persona pulsa el botón).
  async function descargarMarkdown() {
    setDescarga('generando')
    try {
      const texto = datos.texto.datos || (await api.informe(id))
      if (texto.trim() === '') {
        setDescarga('vacio')
        return
      }
      descargar(`informe-${sigla(partido.local)}-${sigla(partido.visitante)}-${id}.md`.toLowerCase(), texto)
      setDescarga('listo')
    } catch {
      setDescarga('vacio')
    }
  }

  const equipo = (nombre: string, color: string) => (
    <div className={estilos.equipo} style={{ '--color-seleccion': color } as CSSProperties}>
      <Bandera seleccion={nombre} />
      <span className={estilos.sigla}>{sigla(nombre)}</span>
      <span className={estilos.nombre}>{nombreSeleccion(nombre)}</span>
    </div>
  )

  return (
    <main className={estilos.informe}>
      <div className={estilos.acciones}>
        <Volver a={`/partido/${id}`}>Volver al partido</Volver>
        <button
          type="button"
          className={estilos.boton}
          onClick={descargarMarkdown}
          disabled={descarga === 'generando'}
        >
          <Download aria-hidden="true" size={18} />
          {descarga === 'generando' ? 'Preparando…' : 'Descargar Markdown'}
        </button>
        <button type="button" className={estilos.boton} onClick={() => window.print()}>
          <Printer aria-hidden="true" size={18} />
          Descargar PDF
        </button>
        {descarga === 'vacio' && (
          <p role="status" className={`${estilos.aviso} sub`}>
            El informe en Markdown aún no está generado. Pruébalo de nuevo cuando el Analista lo haya escrito.
          </p>
        )}
      </div>

      <header className={`panel ${estilos.cabecera}`}>
        <h1 className="solo-lectores">
          Informe: {nombreSeleccion(partido.local)} {partido.goles_local}, {nombreSeleccion(partido.visitante)}{' '}
          {partido.goles_visitante}
        </h1>
        {equipo(partido.local, colorLocal)}
        <p className={estilos.resultado} aria-hidden="true">
          <span>{partido.goles_local}</span>
          <span className={estilos.guion}>–</span>
          <span>{partido.goles_visitante}</span>
        </p>
        {equipo(partido.visitante, colorVisitante)}
        <div className={`${estilos.contexto} sub`}>
          <span>
            {FASES[partido.fase] ?? partido.fase} · {fechaLarga(partido.fecha)}
          </span>
          <ChipFuente fuente={datos.partido.fuente} />
        </div>
      </header>

      <div className={estilos.rejilla}>
        <section className={`panel ${estilos.caraACara}`} aria-label="Cifras clave">
          <CaraACara partido={partido} metricas={{ resumen: datos.resumen }} />
        </section>
        <section className={`panel ${estilos.jugadores}`} aria-label="Jugadores destacados">
          <Destacados partido={partido} jugadores={datos.jugadores} />
        </section>
      </div>

      <section className={`panel ${estilos.momentum}`} aria-label="Dominio por tramos">
        <Momentum partido={partido} tramos={{ datos: datos.tramos.datos, fuente: datos.tramos.fuente }} />
      </section>

      <section className={`panel ${estilos.momentos}`} aria-label="Momentos clave">
        <div className="con-fuente">
          <h2>
            Momentos clave
            <span className="sub">Avisos del Observador</span>
          </h2>
          <ChipFuente fuente={datos.momentos.fuente} />
        </div>
        <Momentos id={id} alertas={datos.momentos.datos} />
      </section>

      <p className={`${estilos.cita} sub`}>
        Datos: StatsBomb Open Data. Cada cifra de esta página lleva su fuente en el icono ⓘ.
      </p>
      {/* Pie de papel: la pantalla ya tiene el aviso de arriba y las fuentes en cada ⓘ. */}
      <footer className={estilos.pie}>
        Datos: StatsBomb Open Data, calculados en las tablas gold de Pizarra IA. Informe generado el{' '}
        {new Date().toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' })}.
      </footer>
    </main>
  )
}

function Destacados({ partido, jugadores }: { partido: InformeDatos['partido']['datos']; jugadores: InformeDatos['jugadores'] }) {
  const colores = coloresPartido(partido.local, partido.visitante)
  return (
    <>
      <div className="con-fuente">
        <h2>Quién generó más peligro</h2>
        <ChipFuente fuente={jugadores.fuente} />
      </div>
      <p className="sub">Los 3 de cada selección con más xT del partido.</p>
      <div className={estilos.selecciones}>
        {[partido.local, partido.visitante].map((seleccion, lado) => {
          const filas: XtDeJugador[] = jugadores.datos.filter((fila) => fila.seleccion === seleccion)
          return (
            <div key={seleccion} role="group" aria-label={`Jugadores de ${nombreSeleccion(seleccion)}`}>
              <h3 className={estilos.seleccionJugadores}>{nombreSeleccion(seleccion)}</h3>
              {filas.length === 0 ? (
                <p className="sub">Sin datos de xT.</p>
              ) : (
                <ol className={estilos.filas}>
                  {filas.map((fila) => (
                    <li key={fila.jugador_id}>
                      <Link
                        to={`/partido/${partido.id}/jugador/${fila.jugador_id}`}
                        className={estilos.jugador}
                      >
                        <span className="solo-lectores">
                          {`${apellido(fila)}, ${fila.dorsal !== null ? `dorsal ${fila.dorsal}, ` : ''}xT ${decimal(fila.xt)}. Ver su página`}
                        </span>
                        <CamisetaJugador dorsal={fila.dorsal} color={colores[lado]!} />
                        <span className={estilos.apellido} aria-hidden="true">
                          {apellido(fila)}
                        </span>
                        <span className={estilos.cifra} aria-hidden="true">
                          {decimal(fila.xt)}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          )
        })}
      </div>
    </>
  )
}

/** Línea de tiempo vertical: minuto, icono del tipo, qué pasó y enlace al replay en ese minuto. */
function Momentos({ id, alertas }: { id: number; alertas: Alerta[] }) {
  if (alertas.length === 0) return <p className="sub">El Observador no ha marcado ningún momento en este partido.</p>
  return (
    <ol className={estilos.linea}>
      {alertas.map((alerta) => {
        const { icono: Icono, nombre } = ICONOS[alerta.tipo] ?? GENERICO
        // Con la parte, el minuto se canta como en el Vestuario («45+2'»); sin ella, el de siempre.
        const minuto = alerta.periodo
          ? minutoDeJuego({ periodo: alerta.periodo, minuto: alerta.minuto, segundo: alerta.segundo })
          : `${minutoDeEnlace(alerta)}'`
        return (
          <li key={`${alerta.minuto}-${alerta.segundo}-${alerta.tipo}-${alerta.seleccion}`} className={estilos.momento}>
            <span className={estilos.minuto}>{minuto}</span>
            <span className={estilos.icono} title={nombre}>
              <Icono aria-hidden="true" size={18} />
              <span className="solo-lectores">{nombre}: </span>
            </span>
            <div className={estilos.texto}>
              <p>{tituloAlerta(alerta)}</p>
              <Link to={`/partido/${id}${consultaDelMomento(alerta)}`} className={estilos.ver}>
                Ver en el replay<span className="solo-lectores"> en el {minuto}</span>
              </Link>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
