import type { Metricas, Partido } from '../../api'
import { coloresPartido, sigla } from '../../estilos/selecciones'
import ChipFuente from '../ChipFuente/ChipFuente'
import estilos from './CaraACara.module.css'

interface Fila {
  nombre: string
  local: number | null
  visitante: number | null
  /** Cómo se escribe la cifra. */
  formato: (n: number) => string
  /** Por qué no hay cifra, si falta. */
  nota?: string
}

/** Lo que se escribe en la tarjeta de xG de un partido cuyo origen no trae xG. */
export const SIN_XG = 'sin xG en los datos de origen'

const decimal = (n: number) => n.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const entero = (n: number) => n.toLocaleString('es-ES', { maximumFractionDigits: 0 })
// Como en Torneo, Rival y el radar: un decimal y espacio antes del %.
const porcentaje = (n: number) =>
  `${n.toLocaleString('es-ES', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`

/**
 * Barras enfrentadas con los totales del partido de `resumen_partido` (gold.evento):
 * xG, tiros, pases, acierto de pase y field tilt ya vienen calculados del backend.
 */
export function filasCaraACara(partido: Partido, metricas: Pick<Metricas, 'resumen'>): Fila[] {
  const filas = metricas.resumen.datos
  const de = (seleccion: string) => filas.find((fila) => fila.seleccion === seleccion)
  // Sin fila de una selección no hay cifra, no un cero.
  const campo =
    (nombre: 'xg' | 'tiros' | 'pases_completados' | 'acierto_pase' | 'field_tilt') =>
    (seleccion: string) =>
      de(seleccion)?.[nombre] ?? null
  const fila = (
    nombre: string,
    valor: (seleccion: string) => number | null,
    formato: Fila['formato'],
  ): Fila => ({ nombre, local: valor(partido.local), visitante: valor(partido.visitante), formato })

  // Con tiros pero sin xG en ninguna selección: los datos de origen no lo traen (Wyscout).
  const sinXg = filas.length > 0 && filas.every((f) => f.xg === null)
  // Si algún tiro usa el xG del modelo propio (ADR 0017), la etiqueta lo dice.
  const propio = filas.some((f) => f.fuente_xg === 'propio')
  return [
    {
      ...fila(propio ? 'xG propio' : 'xG', campo('xg'), decimal),
      ...(sinXg && { nota: SIN_XG }),
    },
    fila('Tiros', campo('tiros'), entero),
    fila('Pases completados', campo('pases_completados'), entero),
    fila('Acierto de pase', campo('acierto_pase'), porcentaje),
    fila('Dominio (field tilt del partido)', campo('field_tilt'), porcentaje),
  ]
}

export default function CaraACara({
  partido,
  metricas,
}: {
  partido: Partido
  /** Solo se usa `resumen`: el informe no necesita los tramos. */
  metricas: Pick<Metricas, 'resumen'>
}) {
  const [colorLocal, colorVisitante] = coloresPartido(partido.local, partido.visitante)
  const filas = filasCaraACara(partido, metricas)

  return (
    <>
      <div className="con-fuente">
        <h2>
          Cara a cara
          <span className="sub">
            {/* Durante el replay el marcador va por el minuto, pero estas cifras no. */}
            {sigla(partido.local)} – {sigla(partido.visitante)} · todo el partido
          </span>
        </h2>
        <ChipFuente fuente={metricas.resumen.fuente} />
      </div>
      <ul className={estilos.filas}>
        {filas.map(({ nombre, local, visitante, formato, nota }) => {
          const hayDatos = local !== null && visitante !== null
          const suma = hayDatos ? local + visitante : 0
          const parte = hayDatos && suma > 0 ? (local / suma) * 100 : 50
          const mayor = hayDatos && local !== visitante ? (local > visitante ? 'local' : 'visitante') : undefined
          const cifra = (valor: number | null, lado: 'local' | 'visitante') => (
            <span className={`${estilos.cifra} ${estilos[lado]} ${mayor === lado || (hayDatos && !mayor) ? estilos.mayor : ''}`}>
              {valor === null ? '–' : formato(valor)}
            </span>
          )
          return (
            <li key={nombre} className={estilos.fila}>
              <span className={estilos.nombre}>{nombre}</span>
              {cifra(local, 'local')}
              <div
                className={estilos.barra}
                role="img"
                aria-label={
                  hayDatos
                    ? `${nombre}: ${sigla(partido.local)} ${formato(local)}, ${sigla(partido.visitante)} ${formato(visitante)}`
                    : `${nombre}: sin datos`
                }
              >
                <span
                  className={estilos.lado}
                  style={{ width: `calc(${parte}% - 1px)`, background: hayDatos ? colorLocal : undefined }}
                />
                <span
                  className={estilos.lado}
                  style={{ width: `calc(${100 - parte}% - 1px)`, background: hayDatos ? colorVisitante : undefined }}
                />
              </div>
              {cifra(visitante, 'visitante')}
              {nota && <span className={`${estilos.nota} sub`}>{nota}</span>}
            </li>
          )
        })}
      </ul>
    </>
  )
}
