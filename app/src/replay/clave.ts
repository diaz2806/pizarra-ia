/** Qué explicación del Analista es de qué alerta (sin dependencias, para probarlo con Node). */
export interface AlertaClave {
  minuto: number
  segundo: number
  tipo: string
  seleccion: string
  periodo?: number | null
}

/** La clave de antes de T2605, sin la parte: la de las explicaciones ya guardadas. */
const claveVieja = (alerta: AlertaClave) =>
  `${alerta.minuto}-${alerta.segundo}-${alerta.tipo}-${alerta.seleccion}`

/** Con `periodo` la incluye: el 46:10 de la primera parte y el de la segunda no se mezclan. */
export const claveDeAlerta = (alerta: AlertaClave) =>
  alerta.periodo == null ? claveVieja(alerta) : `${claveVieja(alerta)}-p${alerta.periodo}`

/** La explicación de una alerta: con la clave nueva y, si no está, con la vieja (sin parte). */
export const explicacionDe = <T>(
  explicaciones: Record<string, T>,
  alerta: AlertaClave,
): T | undefined => explicaciones[claveDeAlerta(alerta)] ?? explicaciones[claveVieja(alerta)]
