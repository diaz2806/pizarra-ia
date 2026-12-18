import type { Consulta, MetricaTramo, Partido } from '../../api'
import { coloresPartido, sigla } from '../../estilos/selecciones'
import { avance, minutoDeJuego } from '../../replay/juego'
import type { Replay } from '../../replay/useReplay'
import ChipFuente from '../ChipFuente/ChipFuente'
import estilos from './Momentum.module.css'

// Medidas del SVG (unidades del viewBox).
const ANCHO = 600
const CENTRO = 96
const MEDIA = 66 // alto máximo de una barra a cada lado
const ALTO = 214
const BARRA = 56

/** Dominio territorial por tramo: arriba la local, abajo la visitante, con las alertas marcadas. */
export default function Momentum({
  partido,
  tramos,
  replay,
}: {
  partido: Partido
  tramos: Consulta<MetricaTramo[]>
  replay: Replay
}) {
  const [colorLocal, colorVisitante] = coloresPartido(partido.local, partido.visitante)
  const nombres = [...new Set(tramos.datos.map((fila) => fila.tramo))]
  const valor = (tramo: string, seleccion: string) =>
    tramos.datos.find((fila) => fila.tramo === tramo && fila.seleccion === seleccion)?.field_tilt ?? null
  const ancho = ANCHO / Math.max(nombres.length, 1)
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
        <li>
          <span className={estilos.tarjeta} aria-hidden="true" />
          Alerta: púlsala para ir a ese minuto
        </li>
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
        {replay.reloj && (
          <line
            x1={avance(replay.reloj, false) * ANCHO}
            x2={avance(replay.reloj, false) * ANCHO}
            y1={CENTRO - MEDIA - 2}
            y2={CENTRO + MEDIA + 4}
            stroke="var(--cal)"
            strokeWidth="1.5"
            opacity="0.7"
          />
        )}

        {/* Una marca por alerta: al pulsarla, el replay salta a ese minuto. */}
        {replay.alertas.map((alerta) => {
          const x = avance(alerta, false) * ANCHO
          const minuto = minutoDeJuego(alerta)
          return (
            <g
              key={`${alerta.periodo}-${alerta.t}-${alerta.tipo}-${alerta.seleccion}`}
              className={estilos.marca}
              role="button"
              tabIndex={0}
              aria-label={`Ir a la alerta del ${minuto}`}
              onClick={() => replay.saltarA(alerta.t)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  replay.saltarA(alerta.t)
                }
              }}
            >
              <title>{`${minuto} · ${alerta.descripcion}`}</title>
              <rect x={x - 16} y="0" width="32" height={CENTRO + MEDIA + 28} fill="transparent" />
              <line x1={x} x2={x} y1={CENTRO - MEDIA - 2} y2={CENTRO + MEDIA + 4} stroke="var(--amarilla)" strokeWidth="1.5" />
              <rect x={x - 4} y="0" width="8" height="12" rx="1.5" fill="var(--amarilla)" />
            </g>
          )
        })}
      </svg>

      {replay.alertas.length === 0 && (
        <p className="sub">Aún no hay alertas. Pulsa Reproducir para empezar el partido.</p>
      )}
    </>
  )
}
