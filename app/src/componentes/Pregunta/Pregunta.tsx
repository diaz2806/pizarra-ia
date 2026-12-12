import { useEffect, useId, useRef, useState, type FormEvent } from 'react'

import { api, type Partido, type Respuesta } from '../../api'
import { nombreSeleccion } from '../../estilos/selecciones'
import Camiseta from '../Camiseta/Camiseta'
import Sello from '../Vestuario/Sello'
import estilos from './Pregunta.module.css'

/** Mínimo de caracteres que acepta la API (se repite aquí para avisar antes de enviar). */
export const MINIMO_PREGUNTA = 3

type Estado = 'trabajando' | 'error' | 'lista'
interface Turno {
  id: number
  pregunta: string
  estado: Estado
  respuesta?: Respuesta
}

/** Preguntas para empezar, sin tener que escribir. */
export function propuestas(partido: Partido): string[] {
  return [
    '¿Quién dominó el último tramo?',
    '¿Cómo presionó cada selección?',
    `¿Cuál fue el mejor tramo de ${nombreSeleccion(partido.visitante)}?`,
    '¿Qué cambió después del descanso?',
  ]
}

/** Chat con el Analista: cada respuesta lleva sus fuentes y el sello VAR del Crítico. */
export default function Pregunta({ partido }: { partido: Partido }) {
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
    setTurnos((previos) => [...previos, { id, pregunta: limpia, estado: 'trabajando' }])
    setTexto('')
    let final: Pick<Turno, 'estado' | 'respuesta'>
    try {
      final = { estado: 'lista', respuesta: await api.preguntar(partido.id, limpia) }
    } catch {
      final = { estado: 'error' }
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
        {propuestas(partido).map((propuesta) => (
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
              <p className={estilos.quien}>
                <Camiseta agente="analista" estado="trabajando" />
                El Analista está mirando los datos…
              </p>
            )}
            {turno.estado === 'error' && (
              <p className={estilos.fallo}>
                No se ha podido obtener la respuesta. Vuelve a intentarlo en unos segundos.
              </p>
            )}
            {turno.estado === 'lista' && turno.respuesta && (
              <div className={estilos.respuesta}>
                <p className={estilos.quien}>
                  <Camiseta agente="analista" estado={turno.respuesta.verificada ? 'contento' : 'duda'} />
                  Analista
                </p>
                <p className={estilos.texto}>{turno.respuesta.texto}</p>
                <Sello respuesta={turno.respuesta} />
              </div>
            )}
          </li>
        ))}
      </ol>
      {turnos.length === 0 && (
        <p className={estilos.vacio}>
          Aún no has preguntado nada. Elige una propuesta o escribe tu pregunta: el Analista responde con
          datos del partido y el Crítico comprueba cada cifra antes de darla por buena.
        </p>
      )}
      <p role="status" className="solo-lectores">
        {anuncio}
      </p>

      <form className={estilos.formulario} onSubmit={enviar} noValidate>
        <label htmlFor={idCampo} className={estilos.etiqueta}>
          Tu pregunta sobre el partido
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
