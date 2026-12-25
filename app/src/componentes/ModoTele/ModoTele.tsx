import { useEffect, useState } from 'react'

import type { Consulta, Partido } from '../../api'
import { minutoDeJuego } from '../../replay/juego'
import { claveDeAlerta, explicacionDe, type Replay } from '../../replay/useReplay'
import Campo from '../Campo/Campo'
import Camiseta from '../Camiseta/Camiseta'
import Controles from '../Marcador/Controles'
import Marcador from '../Marcador/Marcador'
import Sello from '../Vestuario/Sello'
import { tituloAlerta } from '../Vestuario/titulo'
import { OCULTAR_CONTROLES_MS, ROTULO_MS, temporizador } from './logica'
import estilos from './ModoTele.module.css'

/** Eventos que cuentan como «mover el ratón» (o tocar la pantalla) para volver a ver los controles. */
const ACTIVIDAD = ['mousemove', 'pointerdown', 'touchstart', 'keydown'] as const

/**
 * Modo televisión (T1003): pantalla completa con el marcador arriba como rótulo, el campo a todo
 * lo que permita el 3:2 y, abajo, la última alerta del Observador (con una línea del Analista si
 * ya la ha explicado). Los controles se esconden solos. Todo viene del replay: no calcula nada.
 */
export default function ModoTele({
  partido,
  replay,
  alSalir,
}: {
  partido: Consulta<Partido>
  replay: Replay
  alSalir: () => void
}) {
  // Los controles: visibles al entrar y al moverse; a los 3 s quietos se esconden.
  const [controles, setControles] = useState(true)
  useEffect(() => {
    const reloj = temporizador(OCULTAR_CONTROLES_MS, () => setControles(false))
    const mover = () => {
      setControles(true)
      reloj.reiniciar()
    }
    reloj.reiniciar()
    for (const nombre of ACTIVIDAD) window.addEventListener(nombre, mover)
    return () => {
      for (const nombre of ACTIVIDAD) window.removeEventListener(nombre, mover)
      reloj.cancelar()
    }
  }, [])

  // La última alerta, sin adelantar la de un gol que aún espera su secuencia (como el Vestuario).
  const alertas = replay.alertas.filter((alerta) => {
    if (alerta.tipo !== 'gol') return true
    const gol = replay.goles.find(
      (g) => g.seleccion === alerta.seleccion && g.periodo === alerta.periodo && g.t === alerta.t,
    )
    return !(gol && replay.secuencia.enCola.has(gol.n))
  })
  const ultima = alertas[alertas.length - 1]
  const idUltima = ultima && `${claveDeAlerta(ultima)}-${ultima.periodo}`

  // Cada alerta nueva reinicia los ~6 s del rótulo. Sin alerta no hay rótulo.
  const [mostrada, setMostrada] = useState<string | null>(null)
  useEffect(() => {
    setMostrada(idUltima ?? null)
    if (!idUltima) return undefined
    const reloj = temporizador(ROTULO_MS, () => setMostrada(null))
    reloj.reiniciar()
    return () => reloj.cancelar()
  }, [idUltima])
  const explicacion = ultima && explicacionDe(replay.explicaciones, ultima)

  return (
    <div className={estilos.tele} data-modo-tele>
      <Marcador partido={partido} replay={replay} tele />
      <div className={estilos.campo} data-tele-campo>
        <div className={estilos.hueco}>
          <Campo partido={partido.datos} replay={replay} tele />
          {ultima && mostrada === idUltima && (
            <div key={idUltima} className={estilos.rotulo} role="status">
              <span aria-hidden="true">
                <Camiseta agente="observador" tamano={28} />
              </span>
              <div className={estilos.texto}>
                <p className={estilos.minuto}>{minutoDeJuego(ultima)} · Observador</p>
                <h2>{tituloAlerta(ultima)}</h2>
                {explicacion && (
                  <>
                    <p className={estilos.lectura}>{explicacion.texto}</p>
                    <Sello respuesta={explicacion} sinFuentes />
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      <section
        className={`${estilos.controles} ${controles ? '' : estilos.escondidos}`}
        aria-label="Controles del replay"
      >
        <Controles replay={replay} tele alPantallaCompleta={alSalir} />
      </section>
    </div>
  )
}
