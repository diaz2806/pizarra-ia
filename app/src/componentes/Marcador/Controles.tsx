import { Maximize, Minimize, Pause, Play, RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent as TeclaReact, type PointerEvent } from 'react'

import { avance, minutoDeJuego } from '../../replay/juego'
import { VELOCIDADES, type Replay } from '../../replay/useReplay'
import estilos from './Controles.module.css'

const UN_MINUTO = 60

/** El minuto de juego (0, 1…) y su periodo de una parte de la barra (de 0 a 1). */
export function momentoDeBarra(parte: number, prorroga: boolean): { minuto: number; periodo: number } {
  const total = prorroga ? 120 : 90
  const minuto = Math.min(Math.max(Math.floor(parte * total), 0), total - 1)
  const periodo = minuto < 45 ? 1 : minuto < 90 ? 2 : minuto < 105 ? 3 : 4
  return { minuto, periodo }
}

/**
 * Reproducir, velocidad y avance. Espacio: play/pausa; ← y →: un minuto.
 * Con `alPantallaCompleta` suma el botón del modo televisión (T1003), que en `tele` sale de él.
 */
export default function Controles({
  replay,
  tele = false,
  alPantallaCompleta,
}: {
  replay: Replay
  tele?: boolean
  alPantallaCompleta?: () => void
}) {
  const { estado, velocidad, setVelocidad, alternar, saltar, reloj, goles, cortado, abrirEn } = replay
  const barra = useRef<HTMLDivElement>(null)
  // Al pasar el ratón o arrastrar, el minuto al que se iría.
  const [apuntado, setApuntado] = useState<number | null>(null)
  const arrastrando = useRef(false)

  useEffect(() => {
    function tecla(evento: KeyboardEvent) {
      if (evento.altKey || evento.ctrlKey || evento.metaKey) return
      const foco = evento.target as HTMLElement
      if (foco.closest('input, textarea, select, [contenteditable]')) return
      // Las flechas ya mueven pestañas y controles deslizantes: ahí no saltan el replay.
      if (evento.key.startsWith('Arrow') && foco.closest('[role=tab], [role=slider], [role=tablist]')) return
      if (evento.key === 'ArrowLeft') saltar(-UN_MINUTO)
      else if (evento.key === 'ArrowRight') saltar(UN_MINUTO)
      // Sobre un botón o un desplegable, Espacio ya hace lo suyo.
      else if (evento.key === ' ' && !foco.closest('button, summary, a')) alternar()
      else return
      evento.preventDefault()
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  })

  const [texto, Icono] =
    estado === 'reproduciendo'
      ? ['Pausar', Pause]
      : estado === 'terminado'
        ? ['Repetir', RotateCcw]
        : ['Reproducir', Play]
  const prorroga = replay.prorroga
  const jugado = reloj ? avance(reloj, prorroga) * 100 : 0

  const parteDe = (evento: PointerEvent) => {
    const caja = barra.current!.getBoundingClientRect()
    return Math.min(Math.max((evento.clientX - caja.left) / caja.width, 0), 1)
  }
  // Pulsar o arrastrar por la barra lleva el partido a ese minuto (en pausa, con las alertas
  // de antes ya en el Vestuario).
  const ir = (parte: number) => {
    const { minuto, periodo } = momentoDeBarra(parte, prorroga)
    abrirEn(minuto + 1, periodo)
  }
  const tecla = (evento: TeclaReact) => {
    if (evento.key === 'ArrowLeft') saltar(-UN_MINUTO)
    else if (evento.key === 'ArrowRight') saltar(UN_MINUTO)
    else if (evento.key === 'PageDown') saltar(-10 * UN_MINUTO)
    else if (evento.key === 'PageUp') saltar(10 * UN_MINUTO)
    else if (evento.key === 'Home') ir(0)
    else if (evento.key === 'End') ir(1)
    else return
    evento.preventDefault()
  }

  return (
    <div
      className={estilos.controles}
      role="group"
      aria-label="Replay"
      // Lo esperan las capturas antes de saltar por el partido.
      data-descargado={replay.descargado}
    >
      <button type="button" className={estilos.play} onClick={alternar} aria-label={texto}>
        {/* La flecha de repetir es un trazo: con relleno parecería un punto. */}
        <Icono aria-hidden="true" size={18} fill={Icono === RotateCcw ? 'none' : 'currentColor'} />
      </button>
      <div className={estilos.velocidades} role="group" aria-label="Velocidad">
        {VELOCIDADES.map((valor) => (
          <button
            key={valor}
            type="button"
            aria-pressed={velocidad === valor}
            onClick={() => setVelocidad(valor)}
          >
            ×{valor}
          </button>
        ))}
      </div>
      <div
        ref={barra}
        className={estilos.barra}
        role="slider"
        tabIndex={0}
        aria-label="Ir a un minuto del partido"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(jugado)}
        aria-valuetext={reloj ? minutoDeJuego(reloj) : 'Sin empezar'}
        onKeyDown={tecla}
        onPointerDown={(evento) => {
          arrastrando.current = true
          evento.currentTarget.setPointerCapture(evento.pointerId)
          setApuntado(parteDe(evento))
        }}
        onPointerMove={(evento) => setApuntado(parteDe(evento))}
        onPointerUp={(evento) => {
          if (arrastrando.current) ir(parteDe(evento))
          arrastrando.current = false
        }}
        onPointerLeave={() => !arrastrando.current && setApuntado(null)}
        onPointerCancel={() => {
          arrastrando.current = false
          setApuntado(null)
        }}
      >
        <span className={estilos.pista}>
          <i style={{ width: `${arrastrando.current && apuntado !== null ? apuntado * 100 : jugado}%` }} />
          {goles.map((gol) => (
            <s key={gol.n} style={{ left: `${avance(gol, prorroga) * 100}%` }} />
          ))}
        </span>
        {apuntado !== null && (
          <b className={estilos.apuntado} style={{ left: `${apuntado * 100}%` }} aria-hidden="true">
            {momentoDeBarra(apuntado, prorroga).minuto + 1}'
          </b>
        )}
      </div>
      {alPantallaCompleta && (
        <button
          type="button"
          className={estilos.pantalla}
          onClick={alPantallaCompleta}
          aria-label={tele ? 'Salir de pantalla completa' : 'Pantalla completa'}
          title={tele ? 'Salir (Esc o F)' : 'Pantalla completa (F)'}
        >
          {tele ? <Minimize aria-hidden="true" size={20} /> : <Maximize aria-hidden="true" size={20} />}
        </button>
      )}
      {cortado && (
        <p className={estilos.error} role="alert">
          No ha llegado el replay completo. Pulsa Reproducir para volver a intentarlo.
        </p>
      )}
    </div>
  )
}
