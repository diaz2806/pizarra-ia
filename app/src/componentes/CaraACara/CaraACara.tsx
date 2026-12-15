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

const decimal = (n: number) => n.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const entero = (n: number) => n.toLocaleString('es-ES', { maximumFractionDigits: 0 })
const porcentaje = (n: number) => `${entero(n)}%`

/** Barras enfrentadas con las cifras del partido, sumadas desde los tramos de Gold. */
export function filasCaraACara(partido: Partido, metricas: Metricas): Fila[] {
  const tramos = metricas.tramos.datos
  const de = (seleccion: string) => tramos.filter((fila) => fila.seleccion === seleccion)
  const suma = (seleccion: string, campo: 'xg' | 'tiros' | 'pases_completados') =>
    de(seleccion).reduce((total, fila) => total + fila[campo], 0)
  // Sin tramos de una selección no hay cifra, no un cero.
  const hay = (seleccion: string) => de(seleccion).length > 0
  const total = (campo: 'xg' | 'tiros' | 'pases_completados') => (seleccion: string) =>
    hay(seleccion) ? suma(seleccion, campo) : null
  const dominio = (seleccion: string) => {
    const valores = de(seleccion).flatMap((fila) => (fila.field_tilt === null ? [] : [fila.field_tilt]))
    return valores.length ? valores.reduce((a, b) => a + b, 0) / valores.length : null
  }
  const fila = (
    nombre: string,
    valor: (seleccion: string) => number | null,
    formato: Fila['formato'],
  ): Fila => ({ nombre, local: valor(partido.local), visitante: valor(partido.visitante), formato })

  return [
    fila('xG', total('xg'), decimal),
    fila('Tiros', total('tiros'), entero),
    fila('Pases completados', total('pases_completados'), entero),
    {
      nombre: 'Acierto de pase',
      local: null,
      visitante: null,
      formato: porcentaje,
      nota: 'Gold aún no guarda los pases intentados.',
    },
    fila('Dominio (media de los tramos)', dominio, porcentaje),
  ]
}

export default function CaraACara({ partido, metricas }: { partido: Partido; metricas: Metricas }) {
  const [colorLocal, colorVisitante] = coloresPartido(partido.local, partido.visitante)
  const filas = filasCaraACara(partido, metricas)

  return (
    <>
      <div className="con-fuente">
        <h2>
          Cara a cara
          <span className="sub">
            {sigla(partido.local)} – {sigla(partido.visitante)}
          </span>
        </h2>
        <ChipFuente fuente={metricas.tramos.fuente} />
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
