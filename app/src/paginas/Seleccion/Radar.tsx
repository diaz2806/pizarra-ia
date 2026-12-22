import type { Fuente, RasgosEstilo } from '../../api'
import ChipFuente from '../../componentes/ChipFuente/ChipFuente'
import estilos from './Radar.module.css'

type Rasgo = keyof RasgosEstilo
type Rango = { min: number | null; max: number | null }

interface Eje {
  rasgo: Rasgo
  nombre: string
  /** Presión: el PPDA bajo es presionar más, así que el eje va invertido. */
  invertido?: boolean
  unidad: string
  decimales: number
}

const EJES: Eje[] = [
  {
    rasgo: 'ppda',
    nombre: 'Presión',
    invertido: true,
    unidad: '',
    decimales: 1,
  },
  {
    rasgo: 'altura_recuperacion',
    nombre: 'Altura de recuperación',
    unidad: '',
    decimales: 1,
  },
  {
    rasgo: 'field_tilt',
    nombre: 'Dominio',
    unidad: ' %',
    decimales: 1,
  },
  {
    rasgo: 'pases',
    nombre: 'Pases',
    unidad: '',
    decimales: 0,
  },
]

const R = 90 // radio del radar en unidades del viewBox
const CX = 185
const CY = 140
const ANGULOS = [-90, 0, 90, 180].map((grados) => (grados * Math.PI) / 180)

const cifra = (valor: number | null, decimales: number, unidad = '') =>
  valor === null
    ? 'Sin dato'
    : valor.toLocaleString('es-ES', { maximumFractionDigits: decimales }) + unidad

/**
 * Posición 0-1 de un valor en su eje: solo geometría de dibujo. Con rango nulo
 * o sin dato, al centro (0,5).
 */
export function normalizar(valor: number | null, rango: Rango, invertido = false): number {
  if (valor === null || rango.min === null || rango.max === null || rango.max === rango.min)
    return 0.5
  const t = (valor - rango.min) / (rango.max - rango.min)
  return Math.min(1, Math.max(0, invertido ? 1 - t : t))
}

const punto = (i: number, t: number) =>
  [CX + Math.cos(ANGULOS[i]!) * R * t, CY + Math.sin(ANGULOS[i]!) * R * t] as const

/** Rótulo corto de cada eje, junto a su punta: arriba, derecha, abajo, izquierda. */
const ROTULOS = [
  { texto: 'Presión', x: CX, y: CY - R - 10, ancla: 'middle' },
  { texto: 'Altura rec.', x: CX + R + 10, y: CY + 5, ancla: 'start' },
  { texto: 'Dominio', x: CX, y: CY + R + 22, ancla: 'middle' },
  { texto: 'Pases', x: CX - R - 10, y: CY + 5, ancla: 'end' },
] as const

const poligono = (valores: number[]) =>
  valores.map((t, i) => punto(i, t).join(',')).join(' ')

interface Props {
  seleccion: string
  color: string
  valores: RasgosEstilo
  media: RasgosEstilo
  rango: Record<Rasgo, Rango>
  fuente: Fuente
}

/** Radar del estilo de juego: la selección frente a la media del torneo. */
export default function Radar({ seleccion, color, valores, media, rango, fuente }: Props) {
  const propios = EJES.map((e) => normalizar(valores[e.rasgo], rango[e.rasgo], e.invertido))
  const medios = EJES.map((e) => normalizar(media[e.rasgo], rango[e.rasgo], e.invertido))
  const etiquetaAria =
    `Radar del estilo de ${seleccion} frente a la media del torneo: ` +
    EJES.map((e) => `${e.nombre} ${cifra(valores[e.rasgo], e.decimales, e.unidad)}`).join(', ')

  return (
    <figure className={estilos.radar}>
      <svg viewBox="0 0 370 280" role="img" aria-label={etiquetaAria} className={estilos.svg}>
        {[0.25, 0.5, 0.75, 1].map((t) => (
          <polygon key={t} points={poligono(EJES.map(() => t))} className={estilos.anillo} />
        ))}
        {EJES.map((e, i) => (
          <line
            key={e.rasgo}
            x1={CX}
            y1={CY}
            x2={punto(i, 1)[0]}
            y2={punto(i, 1)[1]}
            className={estilos.eje}
          />
        ))}
        {ROTULOS.map((r) => (
          <text key={r.texto} x={r.x} y={r.y} textAnchor={r.ancla} className={estilos.rotulo}>
            {r.texto}
          </text>
        ))}
        <polygon points={poligono(medios)} className={estilos.media} />
        <polygon
          points={poligono(propios)}
          className={estilos.propio}
          fill={color}
          stroke={color}
        />
      </svg>
      <ul className={estilos.cifras}>
        {EJES.map((e) => (
          <li key={e.rasgo}>
            <span className={estilos.nombre}>
              {e.nombre}
              <ChipFuente fuente={fuente} />
            </span>
            <strong>{cifra(valores[e.rasgo], e.decimales, e.unidad)}</strong>
            <small>Media del torneo: {cifra(media[e.rasgo], e.decimales, e.unidad)}</small>
          </li>
        ))}
      </ul>
      <figcaption className={estilos.leyenda}>
        <span>
          <i style={{ background: color }} aria-hidden="true" /> {seleccion}
        </span>
        <span>
          <i className={estilos.guion} aria-hidden="true" /> Media del torneo
        </span>
        <span>Presión usa el PPDA invertido: más fuera = presiona más.</span>
      </figcaption>
      <table className="solo-lectores">
        <caption>Estilo de {seleccion} y media del torneo</caption>
        <thead>
          <tr>
            <th scope="col">Rasgo</th>
            <th scope="col">{seleccion}</th>
            <th scope="col">Media del torneo</th>
          </tr>
        </thead>
        <tbody>
          {EJES.map((e) => (
            <tr key={e.rasgo}>
              <th scope="row">{e.nombre}</th>
              <td>{cifra(valores[e.rasgo], e.decimales, e.unidad)}</td>
              <td>{cifra(media[e.rasgo], e.decimales, e.unidad)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  )
}
