import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { api, modoDemo } from '../../api'
import Camiseta, { type Agente, type Estado } from '../../componentes/Camiseta/Camiseta'
import { comprobarAlineaciones, comprobarEventos, MAX_BYTES } from './comprobar'
import estilos from './MiPartido.module.css'
import Subidos from './Subidos'
import ZonaFichero from './ZonaFichero'

/** La sección del README que explica cómo analizar un partido propio (la escribe T1303). */
export const ENLACE_README = 'https://github.com/diaz2806/pizarra-ia#analiza-tu-propio-partido'

const MAX_NOMBRE = 80

/** Lo que dura cada paso orientativo (ms): el servidor responde de una vez al acabar. */
const PASO_MS = 900

const PASOS: { texto: string; agente: Agente }[] = [
  { texto: 'Subiendo los ficheros', agente: 'observador' },
  { texto: 'Validando con Pandera', agente: 'critico' },
  { texto: 'Calculando métricas', agente: 'analista' },
  { texto: 'Listo', agente: 'analista' },
]

type Fase = 'reposo' | 'procesando' | 'listo' | 'error'

interface Elegido {
  archivo: File
  aviso: string | null
}

async function elegir(archivo: File, comprobar: (texto: string, bytes?: number) => string | null) {
  // Un fichero enorme no se lee entero en el navegador: basta con el tamaño.
  const texto = archivo.size > MAX_BYTES ? '[]' : await archivo.text()
  return { archivo, aviso: comprobar(texto, archivo.size) }
}

/** Los pasos del proceso con la camiseta de cada agente. */
function Pasos({ paso, fase }: { paso: number; fase: Fase }) {
  return (
    <ol className={estilos.pasos} aria-label="Pasos del proceso">
      {PASOS.map(({ texto, agente }, i) => {
        const hecho = i < paso || (fase === 'listo' && i <= paso)
        const actual = i === paso && fase !== 'listo'
        const estado: Estado = hecho
          ? 'contento'
          : actual
            ? fase === 'error'
              ? 'duda'
              : 'trabajando'
            : 'reposo'
        return (
          <li
            key={texto}
            className={`${estilos.paso} ${hecho ? estilos.hecho : ''} ${actual ? estilos.actual : ''}`}
            aria-current={actual ? 'step' : undefined}
          >
            <Camiseta agente={agente} estado={estado} tamano={28} />
            <span>
              <span className={estilos.numero}>{i + 1}</span> {texto}
              {actual && fase === 'error' && <span className="solo-lectores"> (ha fallado)</span>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

function Estatico() {
  return (
    <section className={`panel ${estilos.estatico}`} aria-labelledby="estatico-titulo">
      <h2 id="estatico-titulo">Subir un partido necesita el proyecto en local</h2>
      <p>
        Esta demo es estática: no tiene servidor y no puede procesar ficheros. Para analizar tu propio
        partido, arranca TacticFox en tu ordenador y vuelve a esta página.
      </p>
      <a className={estilos.boton} href={ENLACE_README} target="_blank" rel="noopener noreferrer">
        Cómo analizar tu propio partido (README)
      </a>
    </section>
  )
}

function Formulario({ alSubido }: { alSubido: () => void }) {
  const [eventos, setEventos] = useState<Elegido | null>(null)
  const [alineaciones, setAlineaciones] = useState<Elegido | null>(null)
  const [local, setLocal] = useState('')
  const [visitante, setVisitante] = useState('')
  const [fecha, setFecha] = useState('')
  const [competicion, setCompeticion] = useState('')
  const [fase, setFase] = useState<Fase>('reposo')
  const [paso, setPaso] = useState(0)
  const [partidoId, setPartidoId] = useState<number | null>(null)
  const [motivo, setMotivo] = useState('')

  const procesando = fase === 'procesando'

  // El POST es síncrono: los pasos intermedios son un progreso orientativo mientras dura.
  useEffect(() => {
    if (!procesando) return
    const temporizadores = [1, 2].map((p) => window.setTimeout(() => setPaso(p), p * PASO_MS))
    return () => temporizadores.forEach((t) => window.clearTimeout(t))
  }, [procesando])

  const listo = eventos && alineaciones && local.trim() && visitante.trim()

  async function subir(evento: FormEvent) {
    evento.preventDefault()
    if (!eventos || !alineaciones || !listo) return
    setFase('procesando')
    setPaso(0)
    try {
      const id = await api.subirPartido({
        eventos: eventos.archivo,
        alineaciones: alineaciones.archivo,
        local: local.trim(),
        visitante: visitante.trim(),
        fecha,
        competicion: competicion.trim(),
      })
      setPartidoId(id)
      setPaso(PASOS.length - 1)
      setFase('listo')
      alSubido()
    } catch (error) {
      setMotivo(error instanceof Error ? error.message : 'No se ha podido subir el partido.')
      setFase('error')
    }
  }

  function otro() {
    setEventos(null)
    setAlineaciones(null)
    setLocal('')
    setVisitante('')
    setFecha('')
    setCompeticion('')
    setPartidoId(null)
    setFase('reposo')
    setPaso(0)
  }

  return (
    <form className={`panel ${estilos.formulario}`} onSubmit={subir} aria-labelledby="subir-titulo">
      <h2 id="subir-titulo">Sube tu partido</h2>
      <p className={estilos.ayuda}>
        Necesitas el fichero de eventos y el de alineaciones del partido, en el formato de StatsBomb
        Open Data. Máximo {MAX_BYTES / (1024 * 1024)} MB cada uno.
      </p>

      <div className={estilos.zonas}>
        <ZonaFichero
          etiqueta="Eventos"
          ayuda="events/<id>.json"
          archivo={eventos?.archivo ?? null}
          aviso={eventos?.aviso ?? null}
          deshabilitada={procesando}
          alElegir={async (a) => setEventos(await elegir(a, comprobarEventos))}
        />
        <ZonaFichero
          etiqueta="Alineaciones"
          ayuda="lineups/<id>.json"
          archivo={alineaciones?.archivo ?? null}
          aviso={alineaciones?.aviso ?? null}
          deshabilitada={procesando}
          alElegir={async (a) => setAlineaciones(await elegir(a, comprobarAlineaciones))}
        />
      </div>

      <fieldset className={estilos.datos} disabled={procesando}>
        <legend>Datos del partido</legend>
        <label>
          Local
          <input value={local} onChange={(e) => setLocal(e.target.value)} maxLength={MAX_NOMBRE} required />
        </label>
        <label>
          Visitante
          <input
            value={visitante}
            onChange={(e) => setVisitante(e.target.value)}
            maxLength={MAX_NOMBRE}
            required
          />
        </label>
        <label>
          Fecha
          <input
            value={fecha}
            onChange={(e) => setFecha(e.target.value)}
            placeholder="AAAA-MM-DD"
            inputMode="numeric"
            pattern="\d{4}-\d{2}-\d{2}"
            title="Con el formato AAAA-MM-DD, por ejemplo 2022-12-18"
          />
        </label>
        <label>
          Competición
          <input
            value={competicion}
            onChange={(e) => setCompeticion(e.target.value)}
            maxLength={MAX_NOMBRE}
            placeholder="Mundial 2022"
          />
        </label>
      </fieldset>
      <p className={estilos.ayuda}>
        Local y visitante deben llamarse como en los ficheros. La fecha y la competición son opcionales.
      </p>

      {fase === 'reposo' || fase === 'procesando' ? (
        <button type="submit" className={`${estilos.boton} ${estilos.principal}`} disabled={!listo || procesando}>
          {procesando ? 'Procesando…' : 'Subir y analizar'}
        </button>
      ) : null}

      {fase !== 'reposo' && (
        <div className={estilos.proceso} data-fase={fase}>
          <Pasos paso={paso} fase={fase} />
          {procesando && (
            <p className={estilos.ayuda} role="status">
              Los pasos son orientativos: el servidor avisa cuando ha terminado todo. Puede tardar un poco.
            </p>
          )}
          {fase === 'listo' && partidoId !== null && (
            <div className={estilos.acciones} role="status">
              <Link to={`/partido/${partidoId}`} className={`${estilos.boton} ${estilos.principal}`}>
                Abrir mi partido
              </Link>
              <button type="button" className={estilos.boton} onClick={otro}>
                Subir otro partido
              </button>
            </div>
          )}
          {fase === 'error' && (
            <div className={estilos.error} role="alert">
              <p>
                <strong>No se ha podido subir el partido.</strong> {motivo}
              </p>
              <p>
                Qué hacer: comprueba que son el <code>events</code> y el <code>lineups</code> del mismo
                partido y que los nombres coinciden, y vuelve a intentarlo. Los campos que se piden están en{' '}
                <code>docs/formato-mi-partido.md</code>. No se ha guardado nada.
              </p>
              <button type="button" className={estilos.boton} onClick={() => setFase('reposo')}>
                Volver a intentarlo
              </button>
            </div>
          )}
        </div>
      )}
    </form>
  )
}

/**
 * «Mi partido» (ADR 0010): sube el `events` y el `lineups` de un partido de StatsBomb, sigue
 * el proceso y ábrelo con todas las pantallas. En la demo estática solo explica por qué no se puede.
 */
export default function MiPartido() {
  const [version, setVersion] = useState(0)

  return (
    <main className={estilos.pagina}>
      <Link to="/" className={estilos.volver}>
        Volver al inicio
      </Link>
      <h1 className={estilos.titulo}>Mi partido</h1>
      <p className="sub">
        Analiza cualquier partido con datos de eventos de StatsBomb con las mismas pantallas, agentes y
        métricas que un partido de la Euro.
      </p>
      {modoDemo ? (
        <Estatico />
      ) : (
        <>
          <Formulario alSubido={() => setVersion((v) => v + 1)} />
          <Subidos version={version} />
        </>
      )}
    </main>
  )
}
