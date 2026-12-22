import { Maximize, Minimize, Pause, Play, RotateCcw } from 'lucide-react'
import { useEffect } from 'react'

import { avance, minutoDeJuego } from '../../replay/juego'
import { VELOCIDADES, type Replay } from '../../replay/useReplay'
import estilos from './Controles.module.css'

const UN_MINUTO = 60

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
  const { estado, velocidad, setVelocidad, alternar, saltar, reloj, goles, cortado } = replay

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
  const prorroga = (reloj?.periodo ?? 0) > 2
  const jugado = reloj ? avance(reloj, prorroga) * 100 : 0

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
        className={estilos.barra}
        role="progressbar"
        aria-label="Avance del partido"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(jugado)}
        aria-valuetext={reloj ? minutoDeJuego(reloj) : 'Sin empezar'}
      >
        <i style={{ width: `${jugado}%` }} />
        {goles.map((gol) => (
          <s key={gol.n} style={{ left: `${avance(gol, prorroga) * 100}%` }} />
        ))}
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
