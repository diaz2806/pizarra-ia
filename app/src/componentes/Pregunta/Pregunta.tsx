import { Check, CircleCheck, Share2 } from 'lucide-react'
import { useEffect, useId, useRef, useState, type FormEvent } from 'react'

import { api, modoDemo, tieneRespuesta, type Partido, type PasoAnalista, type Respuesta } from '../../api'
import { SinRespuestaGuardada } from '../../api/estatico'
import { compartirImagen, generarImagen, nombreFichero, recortarParaTarjeta } from '../../compartir'
import { nombreSeleccion } from '../../estilos/selecciones'
import Bandera from '../Bandera/Bandera'
import Camiseta from '../Camiseta/Camiseta'
import Sello from '../Vestuario/Sello'
import estilos from './Pregunta.module.css'
import propuestasJson from './propuestas.json'

/** Mínimo de caracteres que acepta la API (se repite aquí para avisar antes de enviar). */
export const MINIMO_PREGUNTA = 3

type Estado = 'trabajando' | 'error' | 'lista'
interface Turno {
  id: number
  pregunta: string
  estado: Estado
  pasos: PasoAnalista[]
  respuesta?: Respuesta
  /** Por qué no hay respuesta, si no es un fallo (la demo no tiene esa pregunta). */
  aviso?: string
}

/**
 * Preguntas para empezar, sin tener que escribir. Son las mismas para todos los
 * partidos: `scripts/precalentar.py` las responde de antemano y llegan al momento.
 */
export const PROPUESTAS: string[] = propuestasJson

/** Preguntas para empezar sobre todo el torneo (de la evaluación del RAG, `eval/regresion`). */
export const PROPUESTAS_TORNEO: string[] = [
  '¿Contra qué selección jugó España la semifinal?',
  '¿Con qué resultado ganó España la semifinal?',
  '¿Qué selección presionó más en la semifinal entre Países Bajos e Inglaterra?',
  '¿Cuántos goles marcó España en toda la Euro?',
]

/** Qué consulta cada herramienta del Analista, dicho para la grada. */
const CONSULTAS: Record<string, string> = {
  listar_partidos: 'la lista de partidos',
  partido: 'los datos del partido',
  resumen_partido: 'los totales del partido',
  goles_y_ocasiones: 'los goles y las ocasiones',
  estadisticas_jugadores: 'las estadísticas de los jugadores',
  cambios_tacticos: 'los cambios tácticos',
  alineaciones: 'las alineaciones',
  metricas_partido: 'la presión y las formaciones',
  metricas_tramos: 'el dominio por tramos',
  eventos: 'las jugadas',
  buscar_jugador: 'un jugador',
  red_pases: 'la red de pases',
  xt_jugadores: 'la amenaza (xT) de los jugadores',
  xt_selecciones: 'la amenaza (xT) de cada selección',
  estilo_juego: 'los estilos de juego',
}

/** Un paso del Analista en una frase. */
export function describirPaso(paso: PasoAnalista): string {
  switch (paso.paso) {
    case 'herramienta':
      return `Consulta ${CONSULTAS[paso.herramienta] ?? paso.herramienta.replaceAll('_', ' ')}`
    case 'verificando':
      return 'El Crítico comprueba cada cifra'
    case 'reescribiendo':
      return 'El Crítico rechaza un borrador: el Analista lo reescribe'
  }
}

/** La tarjeta que se convierte en imagen: 1080 × 1350, fuera de pantalla hasta que se dibuja. */
function TarjetaImagen({
  pregunta,
  respuesta,
  partido,
}: {
  pregunta: string
  respuesta: Respuesta
  partido?: Partido
}) {
  const tablas = [...new Set(respuesta.fuentes.map((fuente) => fuente.tabla))]
  return (
    <div className={estilos.tarjeta} data-tarjeta-compartir>
      {/* La marca como en la cabecera: logo, «Tactic» en cal y «Fox» en zorro. */}
      <p className={estilos.tarjetaMarca}>
        <img src={`${import.meta.env.BASE_URL}tacticfox-logo-128.png`} alt="" width="72" height="72" />
        <span>
          Tactic<span className={estilos.tarjetaFox}>Fox</span>
        </span>
      </p>
      {partido && (
        <p className={estilos.tarjetaPartido}>
          <Bandera seleccion={partido.local} /> {nombreSeleccion(partido.local)} {partido.goles_local}–{partido.goles_visitante}{' '}
          {nombreSeleccion(partido.visitante)} <Bandera seleccion={partido.visitante} />
          {partido.penaltis_local != null && partido.penaltis_visitante != null && (
            <small>
              ({partido.penaltis_local}–{partido.penaltis_visitante} pen.)
            </small>
          )}
        </p>
      )}
      <div className={estilos.tarjetaCuerpo}>
        <p className={estilos.tarjetaPregunta}>{pregunta}</p>
        <p className={estilos.tarjetaTexto}>{recortarParaTarjeta(respuesta.texto)}</p>
      </div>
      <div className={estilos.tarjetaPie}>
        <p className={estilos.tarjetaSello}>
          <CircleCheck size={36} aria-hidden="true" /> Verificado por el Crítico
        </p>
        <p className={estilos.tarjetaFuente}>Fuente: {tablas.length ? tablas.join(', ') : 'Gold'} · StatsBomb Open Data</p>
      </div>
    </div>
  )
}

/** Botón «Compartir»: solo se pinta en respuestas verificadas. */
function BotonCompartir({
  pregunta,
  respuesta,
  partido,
}: {
  pregunta: string
  respuesta: Respuesta
  partido?: Partido
}) {
  const [dibujando, setDibujando] = useState(false)
  const [aviso, setAviso] = useState('')
  const tarjeta = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!dibujando) return
    let vigente = true
    void (async () => {
      try {
        const nodo = tarjeta.current?.firstElementChild as HTMLElement | null
        if (!nodo) return
        await document.fonts?.ready
        const imagen = await generarImagen(nodo)
        const resultado = await compartirImagen(imagen, nombreFichero(pregunta))
        if (vigente) setAviso(resultado === 'descargada' ? 'Imagen descargada.' : '')
      } catch {
        if (vigente) setAviso('No se ha podido generar la imagen.')
      } finally {
        if (vigente) setDibujando(false)
      }
    })()
    return () => {
      vigente = false
    }
  }, [dibujando, pregunta])

  if (!respuesta.verificada) return null
  return (
    <div className={estilos.compartir}>
      <button type="button" className={estilos.botonCompartir} aria-disabled={dibujando} onClick={() => !dibujando && (setAviso(''), setDibujando(true))}>
        <Share2 size={14} aria-hidden="true" /> {dibujando ? 'Generando…' : 'Compartir'}
      </button>
      {aviso && (
        <span role="status" className="sub">
          {aviso}
        </span>
      )}
      {dibujando && (
        <div className={estilos.fueraDePantalla} ref={tarjeta} aria-hidden="true">
          <TarjetaImagen pregunta={pregunta} respuesta={respuesta} partido={partido} />
        </div>
      )}
    </div>
  )
}

/**
 * Chat con el Analista: cada respuesta lleva sus fuentes y el sello VAR del Crítico.
 * Sin `partido`, la pregunta es sobre todo el torneo.
 */
export default function Pregunta({
  partido,
  propuestasTorneo = PROPUESTAS_TORNEO,
}: {
  partido?: Partido
  /** Preguntas para empezar sobre el torneo (sin partido); las de la Euro por defecto. */
  propuestasTorneo?: string[]
}) {
  const todas = partido ? PROPUESTAS : propuestasTorneo
  // En la demo no hay modelo: solo se proponen las preguntas con respuesta guardada.
  const [conRespuesta, setConRespuesta] = useState<string[]>([])
  const partidoId = partido?.id ?? null
  useEffect(() => {
    if (!modoDemo) return
    let vigente = true
    void Promise.all(todas.map((p) => tieneRespuesta(partidoId, p))).then((tienen) => {
      if (vigente) setConRespuesta(todas.filter((_, i) => tienen[i]))
    })
    return () => {
      vigente = false
    }
  }, [todas, partidoId])
  const propuestas = modoDemo ? conRespuesta : todas
  const ambito = partido ? 'el partido' : 'el torneo'
  const deAmbito = partido ? 'del partido' : 'del torneo'
  const [turnos, setTurnos] = useState<Turno[]>([])
  const [texto, setTexto] = useState('')
  const [error, setError] = useState('')
  const [anuncio, setAnuncio] = useState('')
  const registro = useRef<HTMLOListElement>(null)
  const campo = useRef<HTMLInputElement>(null)
  const idCampo = useId()
  const idError = useId()
  const ocupado = turnos.some((turno) => turno.estado === 'trabajando')

  // Cada turno nuevo o respondido se deja a la vista.
  useEffect(() => {
    const el = registro.current
    if (el) el.scrollTop = el.scrollHeight
  }, [turnos])

  async function preguntar(pregunta: string) {
    const limpia = pregunta.trim()
    if (ocupado) return
    if (limpia.length < MINIMO_PREGUNTA) {
      setError(`Escribe al menos ${MINIMO_PREGUNTA} caracteres para preguntar.`)
      campo.current?.focus()
      return
    }
    setError('')
    setAnuncio('El Analista está mirando los datos.')
    const id = turnos.length
    setTurnos((previos) => [...previos, { id, pregunta: limpia, estado: 'trabajando', pasos: [] }])
    setTexto('')
    const alProgreso = (paso: PasoAnalista) =>
      setTurnos((previos) =>
        previos.map((turno) => (turno.id === id ? { ...turno, pasos: [...turno.pasos, paso] } : turno)),
      )
    let final: Pick<Turno, 'estado' | 'respuesta' | 'aviso'>
    try {
      const respuesta = partido
        ? await api.preguntar(partido.id, limpia, alProgreso)
        : await api.preguntarDelTorneo(limpia, alProgreso)
      final = { estado: 'lista', respuesta }
    } catch (fallo) {
      // En la demo, una pregunta sin respuesta guardada no es un fallo: se dice por qué.
      final = {
        estado: 'error',
        aviso: fallo instanceof SinRespuestaGuardada ? fallo.message : undefined,
      }
    }
    setTurnos((previos) => previos.map((turno) => (turno.id === id ? { ...turno, ...final } : turno)))
    // Un único anuncio por respuesta: el registro no es una región viva.
    setAnuncio(
      final.estado === 'lista' && final.respuesta
        ? `Respuesta del Analista, ${final.respuesta.verificada ? 'verificada' : 'sin verificar'}: ${final.respuesta.texto}`
        : 'No se ha podido obtener la respuesta.',
    )
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    // El foco vuelve al campo para poder seguir preguntando.
    campo.current?.focus()
    void preguntar(texto)
  }

  return (
    <>
      <h2>Pregunta al Analista</h2>

      <ul className={estilos.propuestas} aria-label="Preguntas propuestas">
        {propuestas.map((propuesta) => (
          <li key={propuesta}>
            <button
              type="button"
              className={estilos.chip}
              aria-disabled={ocupado}
              onClick={() => void preguntar(propuesta)}
            >
              {propuesta}
            </button>
          </li>
        ))}
      </ul>

      <ol className={estilos.registro} ref={registro} aria-label="Conversación">
        {turnos.map((turno) => (
          <li key={turno.id} className={estilos.turno}>
            <p className={estilos.tuya}>{turno.pregunta}</p>
            {turno.estado === 'trabajando' && (
              <div className={estilos.respuesta}>
                <p className={estilos.quien}>
                  <Camiseta agente="analista" estado="trabajando" />
                  El Analista está mirando los datos…
                </p>
                {turno.pasos.length > 0 && (
                  <ol className={estilos.pasos} aria-label="Lo que está haciendo el Analista">
                    {turno.pasos.map((paso, indice) => {
                      const actual = indice === turno.pasos.length - 1
                      return (
                        <li
                          key={indice}
                          className={actual ? estilos.pasoActual : estilos.paso}
                          aria-current={actual ? 'step' : undefined}
                        >
                          {actual ? (
                            <span className={estilos.punto} aria-hidden="true" />
                          ) : (
                            <Check size={14} aria-hidden="true" />
                          )}
                          {describirPaso(paso)}
                        </li>
                      )
                    })}
                  </ol>
                )}
              </div>
            )}
            {turno.estado === 'error' && (
              <p className={estilos.fallo}>
                {turno.aviso ?? 'No se ha podido obtener la respuesta. Vuelve a intentarlo en unos segundos.'}
              </p>
            )}
            {turno.estado === 'lista' && turno.respuesta && (
              <div className={estilos.respuesta}>
                <p className={estilos.quien}>
                  <Camiseta agente="analista" estado={turno.respuesta.verificada ? 'contento' : 'duda'} />
                  Analista
                  {turno.respuesta.guardada && (
                    <span className={estilos.guardada}>· respuesta ya revisada, al momento</span>
                  )}
                </p>
                <p className={estilos.texto}>{turno.respuesta.texto}</p>
                <Sello respuesta={turno.respuesta} />
                <BotonCompartir pregunta={turno.pregunta} respuesta={turno.respuesta} partido={partido} />
              </div>
            )}
          </li>
        ))}
      </ol>
      {turnos.length === 0 && (
        <p className={estilos.vacio}>
          Aún no has preguntado nada. Elige una propuesta o escribe tu pregunta: el Analista responde con
          datos {deAmbito} y el Crítico comprueba cada cifra antes de darla por buena.
        </p>
      )}
      <p role="status" className="solo-lectores">
        {anuncio}
      </p>

      <form className={estilos.formulario} onSubmit={enviar} noValidate>
        <label htmlFor={idCampo} className={estilos.etiqueta}>
          Tu pregunta sobre {ambito}
        </label>
        <div className={estilos.fila}>
          <input
            id={idCampo}
            ref={campo}
            type="text"
            value={texto}
            onChange={(e) => {
              setTexto(e.target.value)
              if (error) setError('')
            }}
            maxLength={300}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? idError : undefined}
            placeholder="Escribe tu pregunta"
          />
          <button type="submit" aria-disabled={ocupado}>
            {ocupado ? 'Preguntando…' : 'Preguntar'}
          </button>
        </div>
        {error && (
          <p id={idError} role="alert" className={estilos.error}>
            {error}
          </p>
        )}
      </form>
    </>
  )
}
