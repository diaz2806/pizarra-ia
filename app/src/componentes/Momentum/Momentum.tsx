import type { Consulta, MetricaTramo, Partido } from '../../api'
import { coloresPartido, sigla } from '../../estilos/selecciones'
import { avance, minutoDeJuego } from '../../replay/juego'
import type { Replay } from '../../replay/useReplay'
import ChipFuente from '../ChipFuente/ChipFuente'
import { tituloAlerta } from '../Vestuario/titulo'
import estilos from './Momentum.module.css'

// Medidas del SVG (unidades del viewBox).
const ANCHO = 600
const FRANJA = 16 // franja propia de las marcas de alerta, encima de las barras
const CENTRO = FRANJA + 4 + 96 // el eje, 4 de aire bajo la franja
const MEDIA = 66 // alto máximo de una barra a cada lado
const ALTO = 214 + FRANJA + 4
const BARRA = 56
const FICHA = { ancho: 8, alto: 12 }
// Ancho aproximado de un carácter de la etiqueta, para no salirse del viewBox.
// (el peor caso es el móvil, con letra de 20 px) y largo máximo de la etiqueta.
const CARACTER = 11
const MARGEN = 8
const MAXIMO = 40

/** Dominio territorial por tramo: arriba la local, abajo la visitante, con las alertas marcadas. */
export default function Momentum({
  partido,
  tramos,
  replay,
}: {
  partido: Partido
  tramos: Consulta<MetricaTramo[]>
  /** Sin replay (el informe) solo se dibujan los tramos: ni alertas ni reloj. */
  replay?: Replay
}) {
  const alertas = replay?.alertas ?? []
  const [colorLocal, colorVisitante] = coloresPartido(partido.local, partido.visitante)
  const nombres = [...new Set(tramos.datos.map((fila) => fila.tramo))]
  const valor = (tramo: string, seleccion: string) =>
    tramos.datos.find((fila) => fila.tramo === tramo && fila.seleccion === seleccion)?.field_tilt ?? null
  const ancho = ANCHO / Math.max(nombres.length, 1)
  // Con prórroga hay 8 tramos de 15' en el mismo ancho: el eje es de 120', no de 90'.
  const prorroga = nombres.some((nombre) => nombre.startsWith('90-'))
  const entero = (n: number | null) => (n === null ? '–' : `${Math.round(n)}%`)

  return (
    <>
      <div className="con-fuente">
        <h2>
          Quién mandó en cada tramo
          <span className="sub">Dominio territorial</span>
        </h2>
        <ChipFuente fuente={tramos.fuente} />
      </div>
      <ul className={estilos.leyenda}>
        <li>
          <span className={estilos.punto} style={{ background: colorLocal }} aria-hidden="true" />
          {sigla(partido.local)} (arriba)
        </li>
        <li>
          <span className={estilos.punto} style={{ background: colorVisitante }} aria-hidden="true" />
          {sigla(partido.visitante)} (abajo)
        </li>
        {replay && (
          <li>
            <span className={estilos.tarjeta} aria-hidden="true" />
            Alerta: púlsala para ir a ese minuto
          </li>
        )}
      </ul>

      <svg
        className={estilos.grafico}
        viewBox={`0 0 ${ANCHO} ${ALTO}`}
        role="group"
        aria-label="Dominio territorial por tramo"
      >
        <line x1="0" x2={ANCHO} y1={CENTRO} y2={CENTRO} stroke="var(--linea)" strokeWidth="1" />
        {nombres.map((tramo, i) => {
          const local = valor(tramo, partido.local)
          const visitante = valor(tramo, partido.visitante)
          const x = i * ancho + (ancho - BARRA) / 2
          const alto = (n: number | null) => ((n ?? 0) / 100) * MEDIA
          return (
            <g key={tramo}>
              <title>
                {`Tramo ${tramo}: ${sigla(partido.local)} ${entero(local)}, ${sigla(partido.visitante)} ${entero(visitante)}`}
              </title>
              <rect x={x} y={CENTRO - alto(local)} width={BARRA} height={alto(local)} rx="2" fill={colorLocal} />
              <rect x={x} y={CENTRO} width={BARRA} height={alto(visitante)} rx="2" fill={colorVisitante} />
              <text className={estilos.cifra} x={x + BARRA / 2} y={CENTRO - MEDIA - 8} textAnchor="middle">
                {entero(local)}
              </text>
              <text className={estilos.cifra} x={x + BARRA / 2} y={CENTRO + MEDIA + 18} textAnchor="middle">
                {entero(visitante)}
              </text>
              <text className={estilos.tramo} x={x + BARRA / 2} y={ALTO - 6} textAnchor="middle">
                {tramo}'
              </text>
            </g>
          )
        })}

        {/* El momento que se está viendo. */}
        {replay?.reloj && (
          <line
            x1={avance(replay.reloj, prorroga) * ANCHO}
            x2={avance(replay.reloj, prorroga) * ANCHO}
            y1={CENTRO - MEDIA - 2}
            y2={CENTRO + MEDIA + 4}
            stroke="var(--cal)"
            strokeWidth="1.5"
            opacity="0.7"
          />
        )}

        {/* Una marca por alerta: al pulsarla, el replay salta a ese minuto. */}
        {alertas.map((alerta) => {
          const x = avance(alerta, prorroga) * ANCHO
          const minuto = minutoDeJuego(alerta)
          const completa = `${minuto} · ${tituloAlerta(alerta)}`
          // El texto entero sigue en el `<title>` y en el Vestuario.
          const etiqueta = completa.length > MAXIMO ? `${completa.slice(0, MAXIMO - 1)}…` : completa
          // La etiqueta se ancla a la izquierda o a la derecha de la marca si no cabe centrada.
          const mitad = (etiqueta.length * CARACTER) / 2
          const xEtiqueta = Math.min(Math.max(x, mitad + MARGEN), ANCHO - mitad - MARGEN)
          return (
            <g
              key={`${alerta.periodo}-${alerta.t}-${alerta.tipo}-${alerta.seleccion}`}
              className={estilos.marca}
              role="button"
              tabIndex={0}
              aria-label={`Ir a la alerta del ${minuto}`}
              onClick={() => replay?.saltarA(alerta.t)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  replay?.saltarA(alerta.t)
                }
              }}
            >
              <title>{completa}</title>
              <rect x={x - 16} y="0" width="32" height={CENTRO + MEDIA + 28} fill="transparent" />
              {/* Una línea fina y tenue baja de la ficha al eje: no cruza las cifras. */}
              <line
                className={estilos.hilo}
                x1={x}
                x2={x}
                y1={(FRANJA + FICHA.alto) / 2}
                y2={CENTRO}
                stroke="var(--amarilla)"
                strokeWidth="1"
                opacity="0.35"
              />
              <rect
                className={estilos.ficha}
                x={x - FICHA.ancho / 2}
                y={(FRANJA - FICHA.alto) / 2}
                width={FICHA.ancho}
                height={FICHA.alto}
                rx="1.5"
                fill="var(--amarilla)"
              />
              <g className={estilos.etiqueta} aria-hidden="true">
                <text x={xEtiqueta} y={FRANJA - 3} textAnchor="middle">
                  {etiqueta}
                </text>
              </g>
            </g>
          )
        })}
      </svg>

      {replay && alertas.length === 0 && (
        <p className="sub">Aún no hay alertas. Pulsa Reproducir para empezar el partido.</p>
      )}
    </>
  )
}
