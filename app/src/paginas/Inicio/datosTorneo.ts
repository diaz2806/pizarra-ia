import type { FilaRanking, Fuente, Goleador } from '../../api'

export interface DatoTorneo {
  clave: 'goleador' | 'goles' | 'xg' | 'pase'
  titulo: string
  /** La cifra, ya formateada. */
  cifra: string
  /** Quién la logra. */
  quien: string
  /** Selección de la que se enseña la bandera. */
  seleccion: string
  /** Página a la que lleva. */
  enlace: string
  fuente: Fuente
}

/** Cómo se nombran selecciones y jugadores (se inyecta para que esta lógica no dependa de la app). */
export interface Nombres {
  seleccion: (seleccion: string) => string
  jugador: (goleador: Goleador) => string
}

const numero = (valor: number, decimales: number) =>
  valor.toLocaleString('es-ES', { minimumFractionDigits: decimales, maximumFractionDigits: decimales })

/** La fila con el valor más alto (la primera si empatan); ignora las que no tienen valor. */
function maximo<T>(lista: T[], valor: (elemento: T) => number | null): T | undefined {
  let mejor: T | undefined
  let mejorValor = -Infinity
  for (const elemento of lista) {
    const v = valor(elemento)
    if (v !== null && v > mejorValor) {
      mejor = elemento
      mejorValor = v
    }
  }
  return mejor
}

const enlaceSeleccion = (seleccion: string) => `/seleccion/${encodeURIComponent(seleccion)}`

/**
 * Los cuatro datos del torneo de Inicio, sacados de `/torneo`: máximo goleador, selección con
 * más goles, con más xG por partido y con mejor acierto de pase. Si falta la fuente de un
 * dato (lista vacía), no sale. Las cifras son las de Gold, sin tocarlas.
 *
 * Los goleadores no traen el partido, así que no hay página de jugador a la que ir: su dato
 * lleva a «La Euro en datos», donde está la lista completa.
 */
export function datosDelTorneo(
  ranking: { datos: FilaRanking[]; fuente: Fuente } | undefined,
  goleadores: { datos: Goleador[]; fuente: Fuente } | undefined,
  nombres: Nombres,
): DatoTorneo[] {
  const { seleccion: nombreSeleccion, jugador: nombreVisible } = nombres
  const datos: DatoTorneo[] = []

  const goleador = goleadores && maximo(goleadores.datos, (g) => g.goles)
  if (goleador && goleadores)
    datos.push({
      clave: 'goleador',
      titulo: 'Máximo goleador',
      cifra: `${goleador.goles} ${goleador.goles === 1 ? 'gol' : 'goles'}`,
      quien: nombreVisible(goleador),
      seleccion: goleador.seleccion,
      enlace: '/torneo',
      fuente: goleadores.fuente,
    })

  if (ranking) {
    const masGoles = maximo(ranking.datos, (f) => f.goles)
    if (masGoles)
      datos.push({
        clave: 'goles',
        titulo: 'Selección con más goles',
        cifra: `${masGoles.goles} ${masGoles.goles === 1 ? 'gol' : 'goles'}`,
        quien: nombreSeleccion(masGoles.seleccion),
        seleccion: masGoles.seleccion,
        enlace: enlaceSeleccion(masGoles.seleccion),
        fuente: ranking.fuente,
      })
    const masXg = maximo(ranking.datos, (f) => f.xg_por_partido)
    if (masXg && masXg.xg_por_partido !== null)
      datos.push({
        clave: 'xg',
        titulo: 'Más xG por partido',
        cifra: `${numero(masXg.xg_por_partido, 2)} xG`,
        quien: nombreSeleccion(masXg.seleccion),
        seleccion: masXg.seleccion,
        enlace: enlaceSeleccion(masXg.seleccion),
        fuente: ranking.fuente,
      })
    const mejorPase = maximo(ranking.datos, (f) => f.acierto_pase)
    if (mejorPase && mejorPase.acierto_pase !== null)
      datos.push({
        clave: 'pase',
        titulo: 'Mejor acierto de pase',
        cifra: `${numero(mejorPase.acierto_pase, 1)} %`,
        quien: nombreSeleccion(mejorPase.seleccion),
        seleccion: mejorPase.seleccion,
        enlace: enlaceSeleccion(mejorPase.seleccion),
        fuente: ranking.fuente,
      })
  }
  return datos
}
