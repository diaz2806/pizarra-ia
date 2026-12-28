import { Link } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'

import { api, type Respuesta } from '../../api'
import { enlaceAlMomento } from '../../replay/enlace'
import { minutoDeJuego } from '../../replay/juego'
import { explicacionDe, type AlertaDelReplay, type Replay } from '../../replay/useReplay'
import Camiseta from '../Camiseta/Camiseta'
import ChipFuente from '../ChipFuente/ChipFuente'
import Sello from './Sello'
import { tituloAlerta } from './titulo'
import estilos from './Vestuario.module.css'

type Explicacion =
  | { estado: 'trabajando' }
  /** `modelo`: la API respondió, pero el modelo no llegó a redactar nada. */
  | { estado: 'error'; motivo?: 'modelo' }
  | { estado: 'lista'; respuesta: Respuesta; sola?: boolean }

/** El texto que da la API cuando el modelo no llega a redactar (`analista.SIN_RESPUESTA`). */
const SIN_RESPUESTA = 'No se ha podido redactar una respuesta.'
const sinTexto = (respuesta: Respuesta) => respuesta.texto.trim() === SIN_RESPUESTA

/**
 * El Analista explica solo las alertas (llegan por el replay); «¿Por qué?» lo pide
 * para las que aún no tienen explicación, de una en una.
 */
const clave = (alerta: AlertaDelReplay) =>
  `${alerta.periodo}-${alerta.minuto}-${alerta.segundo}-${alerta.tipo}-${alerta.seleccion}`

/** Copia `texto`; sin `navigator.clipboard` (HTTP, navegadores viejos) usa `execCommand`. */
async function copiar(texto: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(texto)
    return true
  } catch {
    const campo = document.createElement('textarea')
    campo.value = texto
    campo.setAttribute('readonly', '')
    campo.style.position = 'fixed'
    campo.style.opacity = '0'
    document.body.appendChild(campo)
    campo.select()
    try {
      return document.execCommand('copy')
    } catch {
      return false
    } finally {
      campo.remove()
    }
  }
}

/** Cuánto se ve «Enlace copiado». */
const AVISO_MS = 2000

/** Alertas del Observador, de más nueva a más vieja, con la explicación y el sello. */
export default function Vestuario({
  partidoId,
  replay,
  className = '',
}: {
  partidoId: number
  replay: Replay
  /** Colocación en la página (rejilla y pestañas del móvil). */
  className?: string
}) {
  const [explicaciones, setExplicaciones] = useState<Record<string, Explicacion>>({})
  // La tarjeta de un gol espera su turno en la cola de la secuencia (T802).
  const golDe = (alerta: AlertaDelReplay) =>
    alerta.tipo === 'gol'
      ? replay.goles.find(
          (gol) => gol.seleccion === alerta.seleccion && gol.periodo === alerta.periodo && gol.t === alerta.t,
        )
      : undefined
  const alertas = replay.alertas.filter((alerta) => {
    const gol = golDe(alerta)
    return !(gol && replay.secuencia.enCola.has(gol.n))
  })
  const { activo, ultimo } = replay.secuencia
  // Los degradados de 24 px solo salen si hay más tarjetas en esa dirección.
  const feed = useRef<HTMLOListElement>(null)
  const [mas, setMas] = useState({ arriba: false, abajo: false })
  const medir = useCallback(() => {
    const el = feed.current
    if (!el) return
    const arriba = el.scrollTop > 1
    const abajo = el.scrollTop + el.clientHeight < el.scrollHeight - 1
    setMas((previo) => (previo.arriba === arriba && previo.abajo === abajo ? previo : { arriba, abajo }))
  }, [])
  useEffect(() => {
    medir()
    const el = feed.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const observador = new ResizeObserver(medir)
    observador.observe(el)
    return () => observador.disconnect()
  }, [medir, alertas.length, explicaciones])
  const ocupado = Object.values(explicaciones).some((e) => e.estado === 'trabajando')

  // «Enlace copiado» (T903): la tarjeta que acaba de copiar, durante unos 2 s.
  const [copiada, setCopiada] = useState<string | null>(null)
  const aviso = useRef<ReturnType<typeof setTimeout>>()
  useEffect(() => () => clearTimeout(aviso.current), [])
  async function copiarEnlace(alerta: AlertaDelReplay) {
    if (!(await copiar(enlaceAlMomento(partidoId, alerta)))) return
    setCopiada(clave(alerta))
    clearTimeout(aviso.current)
    aviso.current = setTimeout(() => setCopiada(null), AVISO_MS)
  }

  async function explicar(alerta: AlertaDelReplay) {
    if (ocupado) return
    const id = clave(alerta)
    setExplicaciones((previas) => ({ ...previas, [id]: { estado: 'trabajando' } }))
    // Se envía la alerta tal cual la emitió la API, sin lo que añade el replay.
    const { t: _t, periodo: _periodo, ...pedida } = alerta
    let nueva: Explicacion
    try {
      const respuesta = await api.explicar(partidoId, pedida)
      // Sin texto (el modelo no ha respondido a tiempo) no hay nada que revisar: se
      // dice así y se deja reintentar, en vez de un «sin verificar» en rojo.
      nueva = sinTexto(respuesta) ? { estado: 'error', motivo: 'modelo' } : { estado: 'lista', respuesta }
    } catch {
      nueva = { estado: 'error' }
    }
    setExplicaciones((previas) => ({ ...previas, [id]: nueva }))
  }

  return (
    <aside className={`${className} ${estilos.vestuario}`} aria-label="Vestuario">
      <div className="con-fuente">
        <h2>
          Vestuario
          <span className="sub">
            {alertas.length === 1 ? '1 alerta' : `${alertas.length} alertas`}
          </span>
        </h2>
        <ChipFuente fuente={{ tabla: 'gold.evento', filtros: { partido_id: partidoId } }} />
      </div>

      <div className={estilos.zonaFeed}>
        <span className={`${estilos.degradado} ${estilos.arriba} ${mas.arriba ? estilos.visible : ''}`} aria-hidden="true" />
        <ol ref={feed} onScroll={medir} className={estilos.feed} aria-live="polite" aria-relevant="additions">
        {alertas
          .map((alerta, i) => ({ alerta, activa: i === alertas.length - 1 }))
          .reverse()
          .map(({ alerta, activa }) => {
            const id = clave(alerta)
            const sola = explicacionDe(replay.explicaciones, alerta)
            const explicacion: Explicacion | undefined =
              explicaciones[id] ??
              (sola && !sinTexto(sola) && { estado: 'lista', respuesta: sola, sola: true })
            const titulo = tituloAlerta(alerta)
            // La tarjeta del gol que se está orquestando entra a ~1,0 s y su punto late dos veces.
            const nGol = golDe(alerta)?.n
            const entraGol = nGol !== undefined && (nGol === activo?.n || nGol === ultimo?.n)
            return (
              <li
                key={id}
                className={`${estilos.alerta} ${activa ? estilos.activa : ''} ${entraGol ? estilos.entraGol : ''}`}
              >
                <div className={estilos.cab}>
                  {alerta.tipo === 'amenaza_sostenida' ? (
                    // Llama: la amenaza que no se apaga (ADR 0008).
                    <svg className={estilos.llama} viewBox="5.5 1.5 13 20" aria-hidden="true">
                      <path d="M12 2c.6 3.1-1.2 4.8-2.8 6.6C7.6 10.4 6 12.3 6 15a6 6 0 0 0 12 0c0-2.2-1-3.9-2.2-5.3-.4 1.3-1 2-1.9 2.4C14.4 8.4 13.6 4.6 12 2Z" />
                    </svg>
                  ) : (
                    <span className={estilos.tarjeta} aria-hidden="true" />
                  )}
                  <span className={estilos.minuto}>
                    {minutoDeJuego(alerta)}
                    {entraGol && <i className={estilos.latido} />}
                  </span>
                  <div className={estilos.texto}>
                    <h3>{titulo}</h3>
                    <p className={estilos.firma}>
                      <span aria-hidden="true">
                        <Camiseta agente="observador" tamano={20} />
                      </span>
                      Observador
                    </p>
                  </div>
                  <button
                    type="button"
                    className={estilos.enlace}
                    title="Copiar enlace a este momento"
                    aria-label={`Copiar enlace a este momento: ${minutoDeJuego(alerta)}`}
                    onClick={() => copiarEnlace(alerta)}
                  >
                    <Link size={16} aria-hidden="true" />
                  </button>
                  {(!explicacion || explicacion.estado === 'error') && (
                    <button
                      type="button"
                      className={estilos.porque}
                      aria-disabled={ocupado}
                      aria-label={`¿Por qué? Explicar la alerta del ${minutoDeJuego(alerta)}`}
                      onClick={() => explicar(alerta)}
                    >
                      {explicacion ? 'Reintentar' : '¿Por qué?'}
                    </button>
                  )}
                </div>

                <p className={estilos.copiado} role="status">
                  {copiada === id ? 'Enlace copiado' : ''}
                </p>
                {explicacion?.estado === 'trabajando' && (
                  <p className={estilos.escribiendo}>
                    <Camiseta agente="analista" estado="trabajando" />
                    El Analista está mirando la jugada…
                  </p>
                )}
                {explicacion?.estado === 'error' && (
                  <p className={estilos.fallo} role="alert">
                    {explicacion.motivo === 'modelo'
                      ? 'El Analista no ha podido redactarla: el modelo de lenguaje no ha respondido a tiempo. Vuelve a intentarlo en unos segundos.'
                      : 'No se ha podido obtener la explicación. Vuelve a intentarlo en unos segundos.'}
                  </p>
                )}
                {explicacion?.estado === 'lista' && (
                  <div className={estilos.explicacion}>
                    <p className={estilos.quien}>
                      <Camiseta
                        agente="analista"
                        estado={explicacion.respuesta.verificada ? 'contento' : 'duda'}
                      />
                      Analista
                      {explicacion.sola && (
                        <span className={estilos.sola}>· lo ha explicado sin que se lo pidas</span>
                      )}
                    </p>
                    <p className={estilos.lectura}>{explicacion.respuesta.texto}</p>
                    <Sello respuesta={explicacion.respuesta} />
                  </div>
                )}
              </li>
            )
          })}
        </ol>
        <span className={`${estilos.degradado} ${estilos.abajo} ${mas.abajo ? estilos.visible : ''}`} aria-hidden="true" />
      </div>

      {alertas.length === 0 && (
        <div className={estilos.vacio}>
          <ul className={estilos.agentes} aria-label="Agentes del equipo">
            <li>
              <Camiseta agente="observador" tamano={64} />
              Observador
            </li>
            <li>
              <Camiseta agente="analista" tamano={64} />
              Analista
            </li>
            <li>
              <Camiseta agente="critico" tamano={64} />
              Crítico
            </li>
          </ul>
          <p className={estilos.ayuda}>
            {replay.estado === 'sin-empezar'
              ? 'Aún no hay alertas. Pulsa Reproducir para empezar el partido: el Observador avisará aquí de goles, cambios de sistema y otros momentos clave, y podrás pedir al Analista que los explique con «¿Por qué?».'
              : 'Aún no ha saltado ninguna alerta en este tramo del partido. El Observador avisará aquí en cuanto detecte algo relevante.'}
          </p>
        </div>
      )}
    </aside>
  )
}
