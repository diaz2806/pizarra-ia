import type { EstadisticasDirecto } from '../../api'

/** Estados de API-Football en que el partido ya no avanza (ADR 0015). */
const FINALES = ['FT', 'AET', 'PEN']
/** Estados en que el balón no rueda aunque el partido no haya acabado. */
const PARADOS = ['NS', 'TBD', 'HT', 'BT', 'SUSP', 'INT', 'PST', 'CANC', 'ABD', 'AWD', 'WO', 'SIN_DATOS']

export const esFinal = (estado: string): boolean => FINALES.includes(estado)

/** ¿Se está jugando ahora? Es lo que enciende el punto rojo de la cabecera. */
export const enJuego = (estado: string): boolean => !esFinal(estado) && !PARADOS.includes(estado)

const TEXTOS: Record<string, string> = {
  NS: 'Sin empezar',
  HT: 'Descanso',
  BT: 'Descanso de la prórroga',
  FT: 'Final del partido',
  AET: 'Final tras la prórroga',
  PEN: 'Final en los penaltis',
  SUSP: 'Suspendido',
  INT: 'Interrumpido',
  PST: 'Aplazado',
  CANC: 'Cancelado',
  ABD: 'Abandonado',
  // No es de API-Football: lo pone la API cuando `scripts/directo.py` deja de grabar.
  SIN_DATOS: 'Sin datos nuevos: el directo se ha parado',
}

/** El estado dicho para la grada: «63'» en juego, «Descanso», «Final del partido»... */
export function textoDeEstado(estado: string, minuto: number | null): string {
  if (TEXTOS[estado]) return TEXTOS[estado]
  return minuto === null ? 'En juego' : `${minuto}'`
}

export interface FilaEstadistica {
  clave: 'tiros' | 'tiros_a_puerta' | 'posesion' | 'corners'
  titulo: string
  unidad: string
}

export const FILAS: FilaEstadistica[] = [
  { clave: 'tiros', titulo: 'Tiros', unidad: '' },
  { clave: 'tiros_a_puerta', titulo: 'A puerta', unidad: '' },
  { clave: 'posesion', titulo: 'Posesión', unidad: ' %' },
  { clave: 'corners', titulo: 'Córners', unidad: '' },
]

/** La cifra de una selección en la lectura, o `null` si la lectura no la trae. */
export function cifraDe(
  lectura: EstadisticasDirecto | undefined,
  seleccion: string,
  clave: FilaEstadistica['clave'],
): number | null {
  const valor = lectura?.por_seleccion[seleccion]?.[clave]
  return typeof valor === 'number' ? valor : null
}
