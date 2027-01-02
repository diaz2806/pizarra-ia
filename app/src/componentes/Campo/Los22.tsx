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
  /** Colorea cada trozo del campo con la selección que tiene más cerca a un jugador. */
  espacios?: boolean
  /** El recorrido de cada jugador en los últimos `SEGUNDOS_ESTELA` segundos. */
  estelas?: boolean
}

/** La rejilla de «Espacios»: celdas de 2 × 2 (60 × 40 en el campo de 120 × 80). */
const CELDA = 2
const COLUMNAS = 120 / CELDA
const FILAS = Math.ceil(80 / CELDA)
const SEGUNDOS_ESTELA = 2

/** Rivales que se pueden dibujar presionando a la vez. */
const MAX_PRESIONAN = 6

/**
 * Los 22 y el balón del seguimiento (ADR 0020), moviéndose con el reloj del replay. Como el
 * balón de *Jugadas*, se pinta con `requestAnimationFrame` escribiendo en el DOM: React solo
 * monta un punto por dorsal de la plantilla y el nombre del que se toca.
 */
function Los22({ vivo, lados, seguimiento, presion = true, lineas = false, espacios = false, estelas = false }: Props) {
  const puntos = useRef(new Map<string, SVGGElement>())
  const balon = useRef<SVGCircleElement | null>(null)
  const anillo = useRef<SVGCircleElement | null>(null)
  const hilos = useRef<(SVGLineElement | null)[]>([])
  const trazos = useRef<Record<Lado, (SVGPolylineElement | null)[]>>({ local: [], visitante: [] })
  const opciones = useRef({ presion, lineas, espacios, estelas })
  opciones.current = { presion, lineas, espacios, estelas }
  const celdas = useRef<(SVGRectElement | null)[]>([])
  // De quién es cada celda, para no repintarla si no cambia (`undefined`: sin pintar aún).
  const duenos = useRef<(Lado | null | undefined)[]>([])
  const rastros = useRef(new Map<string, SVGPolylineElement>())
  const historia = useRef(new Map<string, [number, number, number][]>())
  const ultimo = useRef<{ periodo: number; segundo: number } | null>(null)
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
      // Un salto atrás o de periodo borra las estelas: ya no son el recorrido de verdad.
      const antes = ultimo.current
      if (antes && (antes.periodo !== periodo || segundo < antes.segundo - 0.05 || segundo - antes.segundo > 3)) {
        historia.current.clear()
      }
      ultimo.current = { periodo, segundo }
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
        // Espacios: cada celda, del color de la selección con el jugador más cerca.
        const conEspacios = opciones.current.espacios
        const colorLado: Record<Lado, string> = { local: campo.colorDe(campo.local), visitante: campo.colorDe(campo.visitante) }
        const todos = [...sitio].map(([clave, punto]) => [clave.startsWith('local') ? 'local' : 'visitante', punto] as const)
        celdas.current.forEach((celda, i) => {
          if (!celda) return
          if (!conEspacios || !todos.length) {
            if (duenos.current[i] !== null) {
              celda.style.display = 'none'
              duenos.current[i] = null
            }
            return
          }
          const cx = (i % COLUMNAS) * CELDA + CELDA / 2
          const cy = Math.floor(i / COLUMNAS) * CELDA + CELDA / 2
          let mejor: Lado = 'local'
          let menor = Infinity
          for (const [lado, [px, py]] of todos) {
            const d = (px - cx) ** 2 + (py - cy) ** 2
            if (d < menor) {
              menor = d
              mejor = lado
            }
          }
          if (duenos.current[i] !== mejor) {
            celda.setAttribute('fill', colorLado[mejor])
            celda.style.display = ''
            duenos.current[i] = mejor
          }
        })
        // Estelas: los últimos segundos de cada jugador.
        const conEstelas = opciones.current.estelas
        for (const [clave, rastro] of rastros.current) {
          const punto = sitio.get(clave)
          const lista = historia.current.get(clave) ?? []
          if (punto && (!lista.length || segundo - lista[lista.length - 1]![0] >= 0.1)) lista.push([segundo, punto[0], punto[1]])
          while (lista.length && lista[0]![0] < segundo - SEGUNDOS_ESTELA) lista.shift()
          historia.current.set(clave, lista)
          if (!conEstelas || !punto || lista.length < 2) {
            rastro.style.display = 'none'
            continue
          }
          rastro.setAttribute('points', [...lista.map(([, x, y]) => `${x.toFixed(2)},${y.toFixed(2)}`), `${punto[0].toFixed(2)},${punto[1].toFixed(2)}`].join(' '))
          rastro.style.display = ''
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
      <g data-espacios aria-hidden="true">
        {Array.from({ length: COLUMNAS * FILAS }, (_, i) => (
          <rect
            key={i}
            ref={(el) => {
              // React vuelve a enganchar la ref en cada render: la celda se repinta.
              if (el !== celdas.current[i]) duenos.current[i] = undefined
              celdas.current[i] = escondido(el, celdas.current[i])
            }}
            className={estilos.celdaEspacio}
            x={(i % COLUMNAS) * CELDA}
            y={Math.floor(i / COLUMNAS) * CELDA}
            width={CELDA}
            height={Math.min(CELDA, 80 - Math.floor(i / COLUMNAS) * CELDA)}
          />
        ))}
      </g>
      {(['local', 'visitante'] as const).flatMap((lado) =>
        plantilla(lado).map(([dorsal]) => (
          <polyline
            key={`estela-${lado}-${dorsal}`}
            data-estela
            ref={(el) => {
              const clave = `${lado}-${dorsal}`
              if (el && !rastros.current.has(clave)) el.style.display = 'none'
              if (el) rastros.current.set(clave, el)
              else rastros.current.delete(clave)
            }}
            className={estilos.estela}
            stroke={lados.colorDe(lado === 'local' ? lados.local : lados.visitante)}
          />
        )),
      )}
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
              <ellipse className={estilos.sombra} cx={0.5} cy={0.9} rx={2} ry={1.2} />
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
