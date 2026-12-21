/** Contrato de la API (T20). Las lecturas de Gold tienen la forma de `pizarra.consultas`. */

export interface Fuente {
  tabla: string
  filtros: Record<string, string | number>
  /** La consulta devolvió más filas de las que se muestran. */
  truncado?: boolean
  /** El Analista recibió el resultado recortado. */
  recortado?: boolean
}

export interface Consulta<T> {
  datos: T
  fuente: Fuente
}

export interface Partido {
  id: number
  fecha: string
  fase: string
  local_id: number
  visitante_id: number
  goles_local: number
  goles_visitante: number
  local: string
  visitante: string
}

export interface MetricaPartido {
  partido_id: number
  seleccion_id: number
  seleccion: string
  ppda: number | null
  altura_recuperacion: number | null
  formacion_inicial: string
}

export interface MetricaTramo {
  partido_id: number
  seleccion_id: number
  seleccion: string
  tramo: string
  pases_completados: number
  tiros: number
  xg: number
  field_tilt: number | null
}

export interface Metricas {
  partido: Consulta<MetricaPartido[]>
  tramos: Consulta<MetricaTramo[]>
}

export interface NodoRed {
  jugador_id: number
  jugador: string
  seleccion_id: number
  x: number
  y: number
  pases: number
  /** `null` si no fue titular. */
  dorsal: number | null
}

export interface AristaRed {
  de_id: number
  a_id: number
  de: string
  a: string
  seleccion_id: number
  pases: number
}

export interface RedPases {
  nodos: NodoRed[]
  aristas: AristaRed[]
}

/** Un tiro del partido (`GET /api/partidos/{id}/tiros`), sin la tanda de penaltis. */
export interface TiroDePartido {
  periodo: number
  minuto: number
  segundo: number
  seleccion: string
  jugador: string | null
  /** Campo de 120 × 80 de StatsBomb; cada selección ataca hacia x = 120. */
  x: number | null
  y: number | null
  /** `null` si StatsBomb no lo da. */
  xg: number | null
  resultado: string | null
  es_gol: boolean
  penalti: boolean
}

/** Estilo de juego de una selección en el torneo (`GET /api/selecciones/{s}/estilo`). */
export interface EstiloJuego {
  seleccion_id: number
  /** Nombre en Gold, en inglés (`Spain`). */
  seleccion: string
  /** Número de grupo de estilo: arbitrario, no se enseña. */
  grupo: number
  /** Texto que genera el código, p. ej. «presiona mucho, recupera arriba». */
  etiqueta: string
  /** Partidos usados para las medias. */
  partidos: number
  ppda: number | null
  altura_recuperacion: number | null
  field_tilt: number | null
  /** Pases completados por partido. */
  pases: number | null
  /** Las otras selecciones del mismo grupo de estilo. */
  similares: string[]
}

export interface EventoReplay {
  /** 1 y 2, las partes; 3 y 4, la prórroga; 5, la tanda de penaltis. */
  periodo: number
  minuto: number
  segundo: number
  tipo: string
  seleccion: string
  jugador: string | null
  x: number | null
  y: number | null
  fin_x: number | null
  fin_y: number | null
  xg: number | null
  resultado: string | null
}

export interface Alerta {
  minuto: number
  segundo: number
  tipo: string
  seleccion: string
  descripcion: string
  datos: Record<string, unknown>
}

export interface Veredicto {
  ok: boolean
  cifras_sin_respaldo: string[]
  cifras_respaldadas: { cifra: string; fuente: Fuente }[]
}

export interface Respuesta {
  texto: string
  fuentes: Fuente[]
  veredicto: Veredicto
  verificada: boolean
  /** Ya estaba respondida y verificada: llega al momento, sin pasar por el modelo. */
  guardada?: boolean
}

/** Lo que va haciendo el Analista mientras responde (`pizarra.agentes.analista`). */
export type PasoAnalista =
  | { paso: 'herramienta'; herramienta: string }
  | { paso: 'verificando' }
  | { paso: 'reescribiendo'; sin_respaldo: string[] }

export interface OpcionesReplay {
  velocidad?: number
  /** Minuto del marcador desde el que empezar. */
  desde?: number
}

/** El Analista ha explicado solo una alerta del replay (Analista proactivo). */
export interface ExplicacionReplay {
  alerta: Pick<Alerta, 'minuto' | 'segundo' | 'tipo' | 'seleccion'>
  respuesta: Respuesta
}

export interface ManejadoresReplay {
  alEvento: (evento: EventoReplay) => void
  alAlerta: (alerta: Alerta) => void
  /** Llega detrás de su alerta, cuando el Crítico ya la ha verificado. */
  alExplicacion?: (explicacion: ExplicacionReplay) => void
  /** El flujo se ha cerrado: `completo` si llegó al fin, `false` si se cortó. */
  alCerrar?: (completo: boolean) => void
}

export interface ClienteApi {
  partidos(): Promise<Consulta<Partido[]>>
  partido(id: number): Promise<Consulta<Partido>>
  metricas(id: number): Promise<Metricas>
  redPases(id: number, seleccion: string): Promise<Consulta<RedPases>>
  tiros(id: number): Promise<Consulta<TiroDePartido[]>>
  /** Devuelve la función que detiene el replay. */
  replay(id: number, opciones: OpcionesReplay, manejadores: ManejadoresReplay): () => void
  explicar(id: number, alerta: Alerta): Promise<Respuesta>
  /** `alProgreso` recibe cada paso del Analista antes de la respuesta. */
  preguntar(
    id: number,
    pregunta: string,
    alProgreso?: (paso: PasoAnalista) => void,
  ): Promise<Respuesta>
  /** Pregunta sobre todo el torneo, sin partido; igual que `preguntar`. */
  preguntarDelTorneo(
    pregunta: string,
    alProgreso?: (paso: PasoAnalista) => void,
  ): Promise<Respuesta>
  /** Markdown. */
  informe(id: number): Promise<string>
  /** Markdown del informe de selección (nombre en Gold o id). Vacío si aún no hay datos. */
  informeSeleccion(seleccion: string): Promise<string>
  /** Markdown de «Preparar rival». Vacío si aún no hay datos. */
  prepararRival(seleccion: string): Promise<string>
  /** `null` si aún no se han calculado los estilos de juego. */
  estilo(seleccion: string): Promise<Consulta<EstiloJuego> | null>
}
