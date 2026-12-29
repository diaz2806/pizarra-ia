import { memo, useEffect, useRef, useState } from 'react'

import type { PosicionSeguida } from '../../api'
import { textoSobre } from '../../estilos/selecciones'
import { tiempoVivo, type RelojVivo } from '../../replay/useReplay'
import estilos from './Campo.module.css'
import type { Lados } from './lados'
import { alrededor, mezcla, VENTANA, type DatosSeguimiento } from './useSeguimiento'

type Lado = 'local' | 'visitante'

/** El segundo de juego y el periodo del instante `t` del replay: los de su última jugada más lo que ha pasado. */
export function momentoDeJuego(vivo: RelojVivo, t: number): { periodo: number; segundo: number } {
  const jugadas = vivo.jugadas()
  let [bajo, alto] = [0, jugadas.length]
  while (bajo < alto) {
    const medio = (bajo + alto) >> 1
    if (jugadas[medio]!.t <= t) bajo = medio + 1
    else alto = medio
  }
  const jugada = jugadas[bajo - 1]
  if (!jugada) return { periodo: 1, segundo: 0 }
  return { periodo: jugada.periodo, segundo: jugada.minuto * 60 + jugada.segundo + (t - jugada.t) }
}

interface Props {
  vivo: RelojVivo
  lados: Lados
  seguimiento: DatosSeguimiento
  /** Une a quien lleva el balón con los rivales que lo presionan (a menos de 5 m). */
  presion?: boolean
  /** Une a los jugadores de cada línea (defensa, medio, ataque) de cada selección. */
  lineas?: boolean
}

/** Rivales que se pueden dibujar presionando a la vez. */
const MAX_PRESIONAN = 6

/**
 * Los 22 y el balón del seguimiento (ADR 0020), moviéndose con el reloj del replay. Como el
 * balón de *Jugadas*, se pinta con `requestAnimationFrame` escribiendo en el DOM: React solo
 * monta un punto por dorsal de la plantilla y el nombre del que se toca.
 */
function Los22({ vivo, lados, seguimiento, presion = true, lineas = false }: Props) {
  const puntos = useRef(new Map<string, SVGGElement>())
  const balon = useRef<SVGCircleElement | null>(null)
  const anillo = useRef<SVGCircleElement | null>(null)
  const hilos = useRef<(SVGLineElement | null)[]>([])
  const trazos = useRef<Record<Lado, (SVGPolylineElement | null)[]>>({ local: [], visitante: [] })
  const opciones = useRef({ presion, lineas })
  opciones.current = { presion, lineas }
  const [elegido, setElegido] = useState<string | null>(null)
  const ladosActuales = useRef(lados)
  ladosActuales.current = lados
  const datos = useRef(seguimiento)
  datos.current = seguimiento

  useEffect(() => {
    let fotograma = 0
    function pintar(ahora: number) {
      fotograma = requestAnimationFrame(pintar)
      const { periodo, segundo } = momentoDeJuego(vivo, tiempoVivo(vivo, ahora))
      const k = Math.floor(segundo / VENTANA)
      const lista = datos.current.fotogramas(periodo, k)
      datos.current.fotogramas(periodo, k + 1) // la siguiente, antes de necesitarla
      const par = lista && alrededor(lista, segundo)
      const campo = ladosActuales.current
      const nombres: Record<Lado, string> = { local: campo.local, visitante: campo.visitante }
      const vistos = new Set<string>()
      const sitio = new Map<string, [number, number]>()
      if (par) {
        const [a, b] = par
        for (const lado of ['local', 'visitante'] as const) {
          const despues = new Map(b[lado].map((p) => [p[0], p]))
          for (const p of a[lado] as PosicionSeguida[]) {
            const q = despues.get(p[0]) ?? p
            const x = mezcla(p[1], q[1], a.t, b.t, segundo)
            const y = mezcla(p[2], q[2], a.t, b.t, segundo)
            const [px, py] = campo.punto(nombres[lado], x, y)
            const clave = `${lado}-${p[0]}`
            vistos.add(clave)
            sitio.set(clave, [px, py])
            puntos.current.get(clave)?.setAttribute('transform', `translate(${px.toFixed(2)} ${py.toFixed(2)})`)
          }
          // Las líneas de la selección: por los jugadores de cada una, de banda a banda.
          const suyas = opciones.current.lineas ? (a.lineas?.[lado] ?? null) : null
          trazos.current[lado].forEach((trazo, i) => {
            if (!trazo) return
            const puntosLinea = (suyas?.[i] ?? [])
              .map((dorsal) => sitio.get(`${lado}-${dorsal}`))
              .filter((punto): punto is [number, number] => punto !== undefined)
            if (puntosLinea.length < 2) {
              trazo.style.display = 'none'
              return
            }
            trazo.setAttribute('points', puntosLinea.map(([x, y]) => `${x.toFixed(2)},${y.toFixed(2)}`).join(' '))
            trazo.style.display = ''
          })
        }
        // La presión: quien lleva el balón, con un anillo, y una línea a cada rival que lo presiona.
        const quien = opciones.current.presion ? a.presion : null
        const llevador = quien ? sitio.get(`${quien.lado}-${quien.dorsal}`) : undefined
        const rival = quien?.lado === 'local' ? 'visitante' : 'local'
        if (anillo.current) {
          if (llevador) {
            anillo.current.setAttribute('cx', llevador[0].toFixed(2))
            anillo.current.setAttribute('cy', llevador[1].toFixed(2))
            anillo.current.style.display = ''
          } else anillo.current.style.display = 'none'
        }
        hilos.current.forEach((hilo, i) => {
          if (!hilo) return
          const desde = quien && llevador ? sitio.get(`${rival}-${quien.presionan[i]}`) : undefined
          if (!desde || !llevador) {
            hilo.style.display = 'none'
            return
          }
          hilo.setAttribute('x1', desde[0].toFixed(2))
          hilo.setAttribute('y1', desde[1].toFixed(2))
          hilo.setAttribute('x2', llevador[0].toFixed(2))
          hilo.setAttribute('y2', llevador[1].toFixed(2))
          hilo.style.display = ''
        })
        const bal = balon.current
        if (bal) {
          if (a.balon && b.balon) {
            const [bx, by] = campo.punto(campo.local, mezcla(a.balon[0], b.balon[0], a.t, b.t, segundo), mezcla(a.balon[1], b.balon[1], a.t, b.t, segundo))
            bal.setAttribute('cx', bx.toFixed(2))
            bal.setAttribute('cy', by.toFixed(2))
            bal.style.display = ''
          } else bal.style.display = 'none'
        }
      }
      for (const [clave, g] of puntos.current) g.style.display = vistos.has(clave) ? '' : 'none'
    }
    fotograma = requestAnimationFrame(pintar)
    return () => cancelAnimationFrame(fotograma)
  }, [vivo])

  const plantilla = (lado: Lado) => Object.entries(seguimiento.jugadores[lado])
  // Lo que pinta el bucle empieza escondido; React no vuelve a tocar su estilo.
  const escondido = <T extends SVGElement>(el: T | null, antes: T | null | undefined) => {
    if (el && !antes) el.style.display = 'none'
    return el
  }
  return (
    <g data-capa="seguimiento">
      {(['local', 'visitante'] as const).flatMap((lado) =>
        [0, 1, 2].map((i) => (
          <polyline
            key={`${lado}-linea-${i}`}
            data-linea={lado}
            ref={(el) => {
              trazos.current[lado][i] = escondido(el, trazos.current[lado][i])
            }}
            className={estilos.lineaEquipo}
            stroke={lados.colorDe(lado === 'local' ? lados.local : lados.visitante)}
          />
        )),
      )}
      {Array.from({ length: MAX_PRESIONAN }, (_, i) => (
        <line
          key={`hilo-${i}`}
          data-presiona
          ref={(el) => {
            hilos.current[i] = escondido(el, hilos.current[i])
          }}
          className={estilos.hiloPresion}
        />
      ))}
      <circle
        ref={(el) => {
          anillo.current = escondido(el, anillo.current)
        }}
        className={estilos.anilloPresion}
        r={3}
      />
      {(['local', 'visitante'] as const).flatMap((lado) => {
        const color = lados.colorDe(lado === 'local' ? lados.local : lados.visitante)
        return plantilla(lado).map(([dorsal, jugador]) => {
          const clave = `${lado}-${dorsal}`
          return (
            <g
              key={clave}
              ref={(g) => {
                if (g && !puntos.current.has(clave)) g.style.display = 'none'
                if (g) puntos.current.set(clave, g)
                else puntos.current.delete(clave)
              }}
              data-lado={lado}
              className={estilos.tocable}
              onClick={() => setElegido(elegido === clave ? null : clave)}
            >
              <title>{jugador.nombre}</title>
              <circle r={3.2} fill="transparent" />
              <circle className={`${estilos.seguido} ${jugador.portero ? estilos.portero360 : ''}`} r={1.9} fill={color} />
              <text className={estilos.dorsalSeguido} fill={textoSobre(color)} aria-hidden="true">
                {dorsal}
              </text>
              {elegido === clave && (
                <text className={estilos.etiquetaBalon} x={2.6} y={-2.6}>
                  {jugador.nombre}
                </text>
              )}
            </g>
          )
        })
      })}
      <circle
        ref={(c) => {
          if (c && !balon.current) c.style.display = 'none'
          balon.current = c
        }}
        className={estilos.balonSeguido}
        r={0.9}
      />
    </g>
  )
}

export default memo(Los22)
