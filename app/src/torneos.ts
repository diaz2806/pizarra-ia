/**
 * Los torneos que enseña la app (ADR 0016). El `origen` es el de `pizarra/torneos.py` y el
 * valor de `?torneo=` en la API y en la URL. La Euro es el de por defecto: sin `?torneo=`
 * todo sale como antes.
 */
export interface Ronda {
  /** La fase como la escribe StatsBomb. */
  fase: string
  titulo: string
}

export interface Torneo {
  origen: 'euro2024' | 'copa_america2024' | 'mundial2022'
  nombre: string
  /** «La Euro»: para frases como «los goles de la Euro». */
  corto: string
  /** Con artículo y en minúscula si hace falta: «en la Euro», «en la Copa América». */
  enElTorneo: string
  /** «de la Euro 2024», «del Mundial 2022». */
  delTorneo: string
  /** Si sus selecciones no son todas suyas (el Mundial también las tiene de la Euro), cuáles son. */
  selecciones?: string[]
  /** Eliminatorias del cuadro, de la primera a la final (sin el tercer puesto). */
  rondas: Ronda[]
  /** Grupos de la fase de grupos. */
  grupos: string[]
  /** Fase del partido por el tercer puesto, si la hay: va aparte, junto a la final. */
  tercerPuesto?: string
  /** Preguntas para empezar sobre todo el torneo; sin ellas, las de la Euro. */
  propuestas?: string[]
}

export const EURO_2024: Torneo = {
  origen: 'euro2024',
  nombre: 'Euro 2024',
  corto: 'la Euro',
  enElTorneo: 'en la Euro',
  delTorneo: 'de la Euro 2024',
  rondas: [
    { fase: 'Round of 16', titulo: 'Octavos de final' },
    { fase: 'Quarter-finals', titulo: 'Cuartos de final' },
    { fase: 'Semi-finals', titulo: 'Semifinales' },
    { fase: 'Final', titulo: 'Final' },
  ],
  grupos: ['A', 'B', 'C', 'D', 'E', 'F'],
}

export const COPA_AMERICA_2024: Torneo = {
  origen: 'copa_america2024',
  nombre: 'Copa América 2024',
  corto: 'la Copa América',
  enElTorneo: 'en la Copa América',
  delTorneo: 'de la Copa América 2024',
  rondas: [
    { fase: 'Quarter-finals', titulo: 'Cuartos de final' },
    { fase: 'Semi-finals', titulo: 'Semifinales' },
    { fase: 'Final', titulo: 'Final' },
  ],
  grupos: ['A', 'B', 'C', 'D'],
  tercerPuesto: '3rd Place Final',
  propuestas: [
    '¿Quién ganó la final de la Copa América?',
    '¿Con qué resultado ganó Argentina la semifinal de la Copa América?',
    '¿Qué selección marcó más goles en la Copa América?',
  ],
}

/** Del Mundial 2022 solo las eliminatorias: las que tienen seguimiento de PFF FC (ADR 0020). */
export const MUNDIAL_2022: Torneo = {
  origen: 'mundial2022',
  nombre: 'Mundial 2022',
  corto: 'el Mundial',
  enElTorneo: 'en el Mundial',
  delTorneo: 'del Mundial 2022',
  rondas: [
    { fase: 'Round of 16', titulo: 'Octavos de final' },
    { fase: 'Quarter-finals', titulo: 'Cuartos de final' },
    { fase: 'Semi-finals', titulo: 'Semifinales' },
    { fase: 'Final', titulo: 'Final' },
  ],
  grupos: [],
  tercerPuesto: '3rd Place Final',
  selecciones: [
    'Argentina', 'Australia', 'Brazil', 'Croatia', 'England', 'France', 'Japan', 'Morocco',
    'Netherlands', 'Poland', 'Portugal', 'Senegal', 'South Korea', 'Spain', 'Switzerland', 'United States',
  ],
  propuestas: [
    '¿Quién ganó la final del Mundial 2022?',
    '¿Cómo llegó Marruecos a semifinales?',
    '¿Qué selección marcó más goles en las eliminatorias del Mundial?',
  ],
}

export const TORNEOS: Torneo[] = [EURO_2024, COPA_AMERICA_2024, MUNDIAL_2022]

/** «La Euro en datos», «La Copa América en datos». */
export const enDatos = (torneo: Torneo) =>
  `${torneo.corto.charAt(0).toUpperCase()}${torneo.corto.slice(1)} en datos`

/** El torneo con ese origen; la Euro si no existe o no se da. */
export function torneoDeOrigen(origen: string | null | undefined): Torneo {
  return TORNEOS.find((torneo) => torneo.origen === origen) ?? EURO_2024
}
