const corta = new Intl.DateTimeFormat('es-ES', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const larga = new Intl.DateTimeFormat('es-ES', { day: 'numeric', month: 'long', timeZone: 'UTC' })

/** `fecha` en formato `AAAA-MM-DD`. */
export const fechaCorta = (fecha: string) => corta.format(new Date(fecha))
export const fechaLarga = (fecha: string) => larga.format(new Date(fecha))

/** Fase de StatsBomb -> como se dice aquí. */
export const FASES: Record<string, string> = {
  'Group Stage': 'Fase de grupos',
  'Round of 16': 'Octavos de final',
  'Quarter-finals': 'Cuartos de final',
  'Semi-finals': 'Semifinales',
  '3rd Place Final': 'Tercer puesto',
  Final: 'Final',
}
