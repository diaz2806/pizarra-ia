/**
 * Cómo se nombra a un jugador en la app. StatsBomb da el nombre completo («Nicholas
 * Williams Arthuer») y, a veces, su `apodo` («Nico Williams», el `player_nickname`).
 */
import { apellido } from '../replay/balon'

interface ConNombre {
  jugador: string
  apodo?: string | null
}

/** Para títulos y textos con sitio: el apodo si lo hay; si no, el nombre completo. */
export function nombreVisible({ jugador, apodo }: ConNombre): string {
  return apodo?.trim() || jugador
}

/**
 * Para sitios estrechos (goleadores, balón, rankings, leyendas): el apodo si lo hay; si
 * no, el apellido por el que se le conoce (`apellido`: «Mikel Oyarzabal Ugarte» →
 * «Oyarzabal»).
 */
export function nombreCorto({ jugador, apodo }: ConNombre): string {
  return apodo?.trim() || apellido(jugador)
}
