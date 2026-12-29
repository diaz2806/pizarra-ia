import { memo, useEffect, useRef, useState } from 'react'

import type { FormaSeguida, PosicionSeguida } from '../../api'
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
  /** Pinta el bloque de cada selección (de su jugador de campo más retrasado al más adelantado). */
  bloques?: boolean
}

/**
 * Los 22 y el balón del seguimiento (ADR 0020), moviéndose con el reloj del replay. Como el
 * balón de *Jugadas*, se pinta con `requestAnimationFrame` escribiendo en el DOM: React solo
 * monta un punto por dorsal de la plantilla y el nombre del que se toca.
 */
function Los22({ vivo, lados, seguimiento, bloques = true }: Props) {
  const puntos = useRef(new Map<string, SVGGElement>())
  const balon = useRef<SVGCircleElement | null>(null)
  const bloque = useRef<Record<Lado, SVGRectElement | null>>({ local: null, visitante: null })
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
            puntos.current.get(clave)?.setAttribute('transform', `translate(${px.toFixed(2)} ${py.toFixed(2)})`)
          }
          const rect = bloque.current[lado]
          const forma = a.forma[lado] as FormaSeguida | null
          if (rect) {
            if (forma) {
              const [x1, y1] = campo.punto(nombres[lado], forma.x_min, forma.y_min)
              const [x2, y2] = campo.punto(nombres[lado], forma.x_max, forma.y_max)
              rect.setAttribute('x', String(Math.min(x1, x2)))
              rect.setAttribute('y', String(Math.min(y1, y2)))
              rect.setAttribute('width', String(Math.abs(x2 - x1)))
              rect.setAttribute('height', String(Math.abs(y2 - y1)))
              rect.style.display = ''
            } else rect.style.display = 'none'
          }
        }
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
  return (
    <g data-capa="seguimiento">
      {bloques &&
        (['local', 'visitante'] as const).map((lado) => (
          <rect
            key={lado}
            ref={(r) => {
              // Escondido hasta que el bucle lo coloque; React no vuelve a tocar su estilo.
              if (r && !bloque.current[lado]) r.style.display = 'none'
              bloque.current[lado] = r
            }}
            className={estilos.bloqueVivo}
            stroke={lados.colorDe(lado === 'local' ? lados.local : lados.visitante)}
          />
        ))}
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
