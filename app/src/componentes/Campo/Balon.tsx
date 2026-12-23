import { memo, useEffect, useRef } from 'react'

import { apellido, duracionEstela, estela, posicionBalon } from '../../replay/balon'
import { tiempoVivo, type RelojVivo } from '../../replay/useReplay'
import estilos from './Campo.module.css'
import type { Lados } from './lados'

/** Tramos de la estela: cada uno es una línea que se desvanece más que la anterior. */
const TRAMOS = 9
/** Con poco movimiento (`prefers-reduced-motion`), cada cuánto salta el balón, en ms. */
const SALTO_REDUCIDO = 50

const reducido = () =>
  typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

interface Props {
  vivo: RelojVivo
  lados: Lados
  /** No se dibuja (la secuencia del gol ocupa el campo, o el partido no ha empezado). */
  oculto: boolean
}

/**
 * El balón de la capa *Jugadas*: viaja de un evento al siguiente con una estela corta y la
 * etiqueta de quien lo tiene. Se mueve con `requestAnimationFrame` escribiendo en el DOM
 * (una sola transformación para el balón y su etiqueta): React no lo vuelve a pintar en
 * cada fotograma, y `memo` evita que lo repinte el reloj de 50 ms del replay.
 */
function Balon({ vivo, lados, oculto }: Props) {
  const raiz = useRef<SVGGElement>(null)
  const balon = useRef<SVGGElement>(null)
  const etiqueta = useRef<SVGGElement>(null)
  const punto = useRef<SVGCircleElement>(null)
  const texto = useRef<SVGTextElement>(null)
  const tramos = useRef<(SVGLineElement | null)[]>([])
  // El bucle vive todo el montaje: los lados que lee son siempre los últimos.
  const ladosActuales = useRef(lados)
  ladosActuales.current = lados

  useEffect(() => {
    if (oculto) return
    const poco = reducido()
    let fotograma = 0
    let pintado = ''
    let ultimoSalto = -Infinity
    let nombre = ''

    function pintar(ahora: number) {
      fotograma = requestAnimationFrame(pintar)
      // Sin movimiento, el balón solo salta cuando el reloj de React se mueve (cada 50 ms).
      if (poco && ahora - ultimoSalto < SALTO_REDUCIDO) return
      ultimoSalto = ahora
      const t = poco ? vivo.t : tiempoVivo(vivo, ahora)
      const campo = ladosActuales.current
      const { punto: proyectar, colorDe } = campo
      const jugadas = vivo.jugadas()
      // Nada que repintar si no ha cambiado el instante ni la longitud de lo descargado.
      const clave = `${t}|${jugadas.length}|${colorDe(campo.local)}|${colorDe(campo.visitante)}`
      if (clave === pintado) return
      pintado = clave

      const estado = posicionBalon(jugadas, t, proyectar)
      const g = raiz.current
      if (!g) return
      if (!estado) {
        g.setAttribute('visibility', 'hidden')
        return
      }
      g.setAttribute('visibility', 'visible')
      balon.current?.setAttribute('transform', `translate(${estado.x.toFixed(2)} ${estado.y.toFixed(2)})`)

      // La etiqueta: apellido y punto del color de la selección; cambia de lado junto al borde.
      const etiquetaG = etiqueta.current
      if (etiquetaG) {
        const quien = estado.jugador ? apellido(estado.jugador) : ''
        etiquetaG.setAttribute('visibility', quien ? 'visible' : 'hidden')
        if (quien) {
          if (quien !== nombre && texto.current) texto.current.textContent = quien
          nombre = quien
          punto.current?.setAttribute('fill', colorDe(estado.seleccion))
          const derecha = estado.x > 88
          const abajo = estado.y < 8
          etiquetaG.setAttribute('transform', `translate(${derecha ? -2.4 : 2.4} ${abajo ? 3.2 : -2.6})`)
          texto.current?.setAttribute('text-anchor', derecha ? 'end' : 'start')
          texto.current?.setAttribute('x', derecha ? '-1.5' : '1.5')
          punto.current?.setAttribute('cx', '0')
        }
      }

      // La estela: sin ella con poco movimiento.
      const linea = poco ? [] : estela(jugadas, t, duracionEstela(vivo.velocidad), proyectar, TRAMOS + 1)
      const faltan = TRAMOS - (linea.length - 1)
      tramos.current.forEach((tramo, k) => {
        if (!tramo) return
        const i = k - faltan // el último tramo acaba siempre en el balón
        if (i < 0 || i >= linea.length - 1) {
          tramo.setAttribute('opacity', '0')
          return
        }
        const [x1, y1] = linea[i]!
        const [x2, y2] = linea[i + 1]!
        tramo.setAttribute('x1', x1.toFixed(2))
        tramo.setAttribute('y1', y1.toFixed(2))
        tramo.setAttribute('x2', x2.toFixed(2))
        tramo.setAttribute('y2', y2.toFixed(2))
        tramo.setAttribute('opacity', (0.1 + (0.6 * (i + 1)) / (linea.length - 1)).toFixed(2))
      })
    }

    fotograma = requestAnimationFrame(pintar)
    return () => cancelAnimationFrame(fotograma)
  }, [vivo, oculto, lados.local, lados.visitante])

  if (oculto) return null
  return (
    <g ref={raiz} visibility="hidden" pointerEvents="none" aria-hidden="true">
      {Array.from({ length: TRAMOS }, (_, k) => (
        <line
          key={k}
          ref={(el) => {
            tramos.current[k] = el
          }}
          className={estilos.estela}
          opacity={0}
        />
      ))}
      <g ref={balon} data-balon="">
        {/* Una sola transformación mueve el balón y su etiqueta. */}
        <circle className={estilos.balon} r={1.4} />
        <g ref={etiqueta} visibility="hidden">
          <circle ref={punto} className={estilos.puntoEtiqueta} r={0.9} />
          <text ref={texto} className={estilos.etiquetaBalon} y={0.2} />
        </g>
      </g>
    </g>
  )
}

// Solo se vuelve a pintar si cambian los lados (selecciones o colores) o se oculta.
export default memo(
  Balon,
  (antes, ahora) =>
    antes.vivo === ahora.vivo &&
    antes.oculto === ahora.oculto &&
    antes.lados.local === ahora.lados.local &&
    antes.lados.visitante === ahora.lados.visitante &&
    antes.lados.colorDe(antes.lados.local) === ahora.lados.colorDe(ahora.lados.local) &&
    antes.lados.colorDe(antes.lados.visitante) === ahora.lados.colorDe(ahora.lados.visitante),
)
