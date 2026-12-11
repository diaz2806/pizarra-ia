import { useEffect, useRef, useState, type FormEvent } from 'react'

import { api, type Partido, type Respuesta } from '../../api'
import { nombreSeleccion } from '../../estilos/selecciones'
import Camiseta from '../Camiseta/Camiseta'
import Sello from '../Vestuario/Sello'
import estilos from './Pregunta.module.css'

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
  const registro = useRef<HTMLOListElement>(null)
  const ocupado = turnos.some((turno) => turno.estado === 'trabajando')

  // Cada turno nuevo o respondido se deja a la vista.
  useEffect(() => {
    const el = registro.current
    if (el) el.scrollTop = el.scrollHeight
  }, [turnos])

  async function preguntar(pregunta: string) {
    const limpia = pregunta.trim()
    if (!limpia || ocupado) return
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
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault()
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

      <ol className={estilos.registro} ref={registro} aria-live="polite" aria-label="Conversación">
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
        <p className="sub">Aún no has preguntado nada. Elige una propuesta o escribe tu pregunta.</p>
      )}

      <form className={estilos.formulario} onSubmit={enviar}>
        <input
          type="text"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          maxLength={300}
          aria-label="Tu pregunta sobre el partido"
          placeholder="Escribe tu pregunta"
        />
        <button type="submit" aria-disabled={ocupado || !texto.trim()}>
          Preguntar
        </button>
      </form>
    </>
  )
}
