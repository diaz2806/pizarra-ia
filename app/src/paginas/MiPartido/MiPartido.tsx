import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { api, modoDemo } from '../../api'
import type { FormatoSubida } from '../../api/tipos'
import Camiseta, { type Agente, type Estado } from '../../componentes/Camiseta/Camiseta'
import {
  comprobarAlineaciones,
  comprobarEventos,
  comprobarEventosWyscout,
  comprobarJugadoresWyscout,
  comprobarPartidoWyscout,
  MAX_BYTES,
} from './comprobar'
import Volver from '../../componentes/Volver/Volver'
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

/** Qué ficheros hacen falta en cada formato, y de dónde salen. */
const FORMATOS: Record<
  FormatoSubida,
  { nombre: string; ayuda: string; zonas: { clave: Clave; etiqueta: string; ayuda: string; comprobar: Comprobador }[] }
> = {
  statsbomb: {
    nombre: 'StatsBomb',
    ayuda: 'Necesitas el fichero de eventos y el de alineaciones del partido, en el formato de StatsBomb Open Data.',
    zonas: [
      { clave: 'eventos', etiqueta: 'Eventos', ayuda: 'events/<id>.json', comprobar: comprobarEventos },
      { clave: 'alineaciones', etiqueta: 'Alineaciones', ayuda: 'lineups/<id>.json', comprobar: comprobarAlineaciones },
    ],
  },
  wyscout: {
    nombre: 'Wyscout',
    ayuda:
      'Necesitas los eventos del partido, su entrada de «matches» y los jugadores («players»), en el formato público de Wyscout (v2).',
    zonas: [
      { clave: 'eventos', etiqueta: 'Eventos', ayuda: 'los eventos del partido (events_*.json filtrado)', comprobar: comprobarEventosWyscout },
      { clave: 'partido', etiqueta: 'Partido', ayuda: 'su entrada de matches_*.json', comprobar: comprobarPartidoWyscout },
      { clave: 'jugadores', etiqueta: 'Jugadores', ayuda: 'players.json', comprobar: comprobarJugadoresWyscout },
    ],
  },
}

/** Lo que dice el aviso de Wyscout: sus tiros no traen xG. */
export const AVISO_WYSCOUT =
  'Wyscout no trae xG: los tiros del partido saldrán sin xG («sin xG en los datos de origen»), no con un 0. El resto de métricas, sí.'

type Clave = 'eventos' | 'alineaciones' | 'partido' | 'jugadores'
type Comprobador = (texto: string, bytes?: number) => string | null

function Formulario({ alSubido }: { alSubido: () => void }) {
  const [formato, setFormato] = useState<FormatoSubida>('statsbomb')
  const [ficheros, setFicheros] = useState<Partial<Record<Clave, Elegido>>>({})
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

  const formatoActual = FORMATOS[formato]
  const completos = formatoActual.zonas.every(({ clave }) => ficheros[clave])
  const listo = completos && local.trim() && visitante.trim()

  /** Cambiar de formato cambia los ficheros que hacen falta: los elegidos se descartan. */
  function elegirFormato(nuevo: FormatoSubida) {
    setFormato(nuevo)
    setFicheros({})
  }

  async function subir(evento: FormEvent) {
    evento.preventDefault()
    if (!listo) return
    setFase('procesando')
    setPaso(0)
    try {
      const archivo = (clave: Clave) => ficheros[clave]?.archivo
      const id = await api.subirPartido({
        formato,
        eventos: archivo('eventos')!,
        alineaciones: archivo('alineaciones'),
        partido: archivo('partido'),
        jugadores: archivo('jugadores'),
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
    setFicheros({})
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
      <fieldset className={estilos.formato} disabled={procesando}>
        <legend>Formato de los datos</legend>
        {(Object.keys(FORMATOS) as FormatoSubida[]).map((clave) => (
          <label key={clave} className={estilos.opcionFormato}>
            <input
              type="radio"
              name="formato"
              value={clave}
              checked={formato === clave}
              onChange={() => elegirFormato(clave)}
            />
            {FORMATOS[clave].nombre}
          </label>
        ))}
      </fieldset>
      <p className={estilos.ayuda}>
        {formatoActual.ayuda} Máximo {MAX_BYTES / (1024 * 1024)} MB cada uno.
      </p>
      {formato === 'wyscout' && (
        <p className={estilos.avisoFichero} role="note">
          {AVISO_WYSCOUT}
        </p>
      )}

      <div className={estilos.zonas}>
        {formatoActual.zonas.map(({ clave, etiqueta, ayuda, comprobar }) => (
          <ZonaFichero
            key={`${formato}-${clave}`}
            etiqueta={etiqueta}
            ayuda={ayuda}
            archivo={ficheros[clave]?.archivo ?? null}
            aviso={ficheros[clave]?.aviso ?? null}
            deshabilitada={procesando}
            alElegir={async (a) => {
              const elegido = await elegir(a, comprobar)
              setFicheros((antes) => ({ ...antes, [clave]: elegido }))
            }}
          />
        ))}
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
        <button type="submit" className="boton-principal" disabled={!listo || procesando}>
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
              <Link to={`/partido/${partidoId}`} className="boton-principal">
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
      <Volver a="/">Volver al inicio</Volver>
      <h1 className={estilos.titulo}>Mi partido</h1>
      <p className="sub">
        Analiza cualquier partido con datos de eventos de StatsBomb o Wyscout con las mismas pantallas, agentes y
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
