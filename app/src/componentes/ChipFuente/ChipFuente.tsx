import { Info } from 'lucide-react'

import type { Fuente } from '../../api'
import { useRegistrarFuente } from '../FuentesVista/FuentesVista'
import estilos from './ChipFuente.module.css'

/** Los filtros de una fuente en una frase. */
/** Qué guarda cada tabla de Gold, dicho para cualquiera. */
const TABLAS: Record<string, string> = {
  partido: 'partidos',
  seleccion: 'selecciones',
  jugador: 'jugadores',
  evento: 'jugadas del partido',
  alineacion: 'alineaciones',
  cambio_tactico: 'cambios de sistema',
  metrica_partido: 'métricas del partido',
  metrica_tramo: 'métricas por tramos de 15 minutos',
  red_pases_nodo: 'red de pases',
  red_pases_arista: 'red de pases',
  xt_jugador: 'amenaza (xT) de cada jugador',
  xt_seleccion: 'amenaza (xT) de cada selección',
  xt_rejilla: 'modelo de amenaza (xT)',
  rivales_superados_jugador: 'rivales superados por pase',
  rivales_superados_seleccion: 'rivales superados por pase',
  presion_recibir_jugador: 'presión al recibir',
  linea_defensiva_tramo: 'altura de la línea defensiva',
  estilo_seleccion: 'estilos de juego',
  foto_360: 'posiciones 360',
  area_visible_360: 'posiciones 360',
  partido_directo: 'directo',
  estadistica_directo: 'estadísticas del directo',
  modelo: 'modelo de xG propio',
}

/** «gold.evento, gold.jugador» → «jugadas del partido y jugadores». */
export function describirTablas(fuente: Fuente): string {
  const nombres = fuente.tabla
    .split(',')
    .map((tabla) => tabla.trim().replace(/^gold\./, ''))
    .map((tabla) => TABLAS[tabla] ?? tabla)
  const unicos = [...new Set(nombres)]
  const texto =
    unicos.length > 1 ? `${unicos.slice(0, -1).join(', ')} y ${unicos[unicos.length - 1]}` : unicos[0] ?? ''
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

const TORNEOS: Record<string, string> = {
  euro2024: 'Euro 2024',
  copa_america2024: 'Copa América 2024',
  mundial2022: 'Mundial 2022',
  subido: 'partidos subidos',
  directo: 'directos grabados',
}

/** Un filtro dicho para cualquiera; los que no se conocen, tal cual. */
function filtro(clave: string, valor: unknown): string | null {
  switch (clave) {
    case 'partido_id':
      return null // obvio: la cifra es del partido que se está viendo
    case 'origen':
      return TORNEOS[String(valor)] ?? String(valor)
    case 'por_seleccion':
      return `los ${valor} primeros de cada selección`
    case 'seleccion':
      return String(valor)
    case 'evento_id':
      return null // la jugada que se está viendo
    case 'minuto':
      return `minuto ${valor}`
    case 'tipo':
      return `alerta «${String(valor).replace(/_/g, ' ')}»`
    default:
      return `${clave} = ${valor}`
  }
}

/** Los filtros de la fuente, dichos para cualquiera: «este partido, Copa América 2024». */
export function describirFiltros(fuente: Fuente): string {
  return Object.entries(fuente.filtros)
    .map(([clave, valor]) => filtro(clave, valor))
    .filter(Boolean)
    .join(' · ')
}

/**
 * La fuente de una cifra, a un clic: un icono ⓘ que despliega la tabla de Gold y sus
 * filtros. Además la apunta en «Fuentes de esta vista», al pie de la página.
 */
export default function ChipFuente({ fuente }: { fuente: Fuente }) {
  useRegistrarFuente(fuente)

  return (
    <details className={estilos.fuente}>
      <summary aria-label={`Fuente: ${fuente.tabla}`} title={`Fuente: ${fuente.tabla}`}>
        <Info size={15} aria-hidden="true" />
      </summary>
      <div className={estilos.detalle}>
        <p className={estilos.tabla}>{describirTablas(fuente)}</p>
        {describirFiltros(fuente) && <p>{describirFiltros(fuente)}</p>}
        {/* El nombre técnico, para quien quiera buscarlo en la base de datos. */}
        <p className={estilos.tecnico}>{fuente.tabla}</p>
      </div>
    </details>
  )
}
