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
  /** Lo que falta en los datos (p. ej. «sin datos 360»); `datos` va entonces vacío. */
  aviso?: string
}

/** Un jugador de una foto 360 (ADR 0018): de qué lado está; nombre solo el actor y el portero. */
export interface JugadorVisible {
  /** Compañero de quien hace el evento (o él mismo). */
  companero: boolean
  /** Quien hace el evento. */
  actor: boolean
  portero: boolean
  /** Campo de 120 × 80, como los eventos: la selección del evento ataca hacia x = 120. */
  x: number
  y: number
  /** Nombre en Gold de su selección. */
  seleccion?: string
  /**
   * StatsBomb no dice quién es cada punto: solo se nombra a quien hace la jugada y al
   * portero que estaba en la portería; el resto, `null`.
   */
  nombre?: string | null
}

/** `GET /api/partidos/{id}/foto-360/{evento_id}`: todos los jugadores que se ven en cámara. */
export interface Foto360 {
  evento_id: string
  periodo: number
  minuto: number
  segundo: number
  tipo: string
  seleccion_id: number
  /** Nombre en Gold (`Spain`) de la selección del evento: de quien son los `companero`. */
  seleccion: string
  jugadores: JugadorVisible[]
  /** Lo que abarca la cámara, como pares [x, y]; `null` si no se guardó. */
  area_visible: [number, number][] | null
}

/** Rivales superados por los pases (`GET /api/partidos/{id}/rivales-superados`). */
export interface RivalesSuperados {
  selecciones: FilaRivalesSuperados[]
  jugadores: (FilaRivalesSuperados & { jugador_id: number; jugador: string; apodo: string | null })[]
}

export interface FilaRivalesSuperados {
  seleccion_id: number
  seleccion: string
  /** Pases medibles: con foto 360 en el origen y en el destino. */
  pases: number
  rivales_superados: number
  /** Media por pase medible; `null` sin pases medibles. */
  por_pase: number | null
}

/** Presión al recibir (`GET /api/partidos/{id}/presion-al-recibir`). */
export interface PresionAlRecibir {
  partido: { recepciones: number; presion_media: number | null } | null
  selecciones: { seleccion_id: number; seleccion: string; recepciones: number; presion_media: number | null }[]
  jugadores: {
    jugador_id: number
    jugador: string
    apodo: string | null
    seleccion_id: number
    seleccion: string
    /** Recepciones con foto 360. */
    recepciones: number
    /** Rivales a menos de 5 m de quien recibe, de media. */
    presion_media: number
  }[]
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
  /** `euro2024`, `copa_america2024` (ADR 0016) o `subido` (ADR 0010). */
  origen?: 'euro2024' | 'copa_america2024' | 'mundial2022' | 'subido' | 'directo'
  /**
   * Goles de la tanda de penaltis (`GET /api/partidos/{id}`); `null` si no hubo tanda y
   * ausentes en el listado. No suman a `goles_local` ni a `goles_visitante`.
   */
  penaltis_local?: number | null
  penaltis_visitante?: number | null
}

/** De dónde vienen los ficheros de «Mi partido». */
export type FormatoSubida = 'statsbomb' | 'wyscout'

/**
 * Lo que pide el formulario de «Mi partido»: los ficheros del formato elegido y los datos.
 * StatsBomb: `eventos` y `alineaciones`. Wyscout: `eventos`, `partido` (su entrada de
 * `matches`) y `jugadores` (`players`).
 */
export interface SubidaPartido {
  formato: FormatoSubida
  eventos: File
  alineaciones?: File
  partido?: File
  jugadores?: File
  local: string
  visitante: string
  fecha: string
  competicion: string
}

/** Una métrica y si se podrá calcular con el fichero; si no, el motivo («sin xG»). */
export interface MetricaCalculable {
  metrica: string
  calculable: boolean
  motivo: string | null
}

/** Lo que devuelve `POST /api/mi-partido/comprobar`: se calcula sin guardar nada. */
export interface ComprobacionPartido {
  formato: FormatoSubida
  equipos: string[]
  eventos: number
  metricas: MetricaCalculable[]
}

/** Los ficheros que se comprueban; el formato lo detecta el servidor. */
export type FicherosComprobar = Pick<SubidaPartido, 'eventos' | 'alineaciones' | 'partido' | 'jugadores'>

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

/** Totales de una selección en el partido (`resumen_partido`, sobre gold.evento). */
export interface ResumenSeleccion {
  seleccion_id: number
  seleccion: string
  goles: number
  tiros: number
  tiros_a_puerta: number
  /** `null` si los datos de origen no traen xG (Wyscout): no es un 0. */
  xg: number | null
  /** `propio` si algún tiro usa el xG del modelo de TacticFox (ADR 0017). */
  fuente_xg?: 'statsbomb' | 'propio' | null
  pases: number
  pases_completados: number
  pases_ultimo_tercio: number
  acierto_pase: number | null
  field_tilt: number | null
}

export interface Metricas {
  partido: Consulta<MetricaPartido[]>
  tramos: Consulta<MetricaTramo[]>
  resumen: Consulta<ResumenSeleccion[]>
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

/** Una zona de la rejilla de xT (12 × 8) con el xT que generó la selección desde ella. */
export interface ZonaXt {
  /** 0 .. 11, de la propia portería al ataque (en los datos, sin invertir). */
  columna: number
  /** 0 .. 7. */
  fila: number
  xt: number
}

export interface XtDeSeleccion {
  seleccion: string
  seleccion_id: number
  /** Solo las zonas con xT positivo. */
  zonas: ZonaXt[]
  /** El mayor `xt` de sus zonas (0 si no hay): la escala de la capa. */
  maximo: number
}

/** `GET /api/partidos/{id}/xt-zonas`: vacío (`selecciones: []`) si Gold no tiene la rejilla. */
export interface XtZonas {
  columnas: number
  filas: number
  selecciones: XtDeSeleccion[]
}

/** `[dorsal, x, y]`, en las coordenadas de su selección (ataca hacia x = 120). */
export type PosicionSeguida = [number, number, number]

/** El bloque de una selección en un fotograma de seguimiento; metros en `largo`, `ancho` y `linea`. */
export interface FormaSeguida {
  largo: number
  ancho: number
  linea: number
  x_min: number
  x_max: number
  y_min: number
  y_max: number
}

export interface FotogramaSeguimiento {
  /** Segundos de juego (`minuto * 60 + segundo`). */
  t: number
  periodo: number
  /** En las coordenadas del local; `null` si no se ve. */
  balon: [number, number] | null
  local: PosicionSeguida[]
  visitante: PosicionSeguida[]
  forma: { local: FormaSeguida | null; visitante: FormaSeguida | null }
  /** Defensa, medio y ataque de cada selección: dorsales de banda a banda. */
  lineas: { local: number[][] | null; visitante: number[][] | null }
  /** Quién lleva el balón y qué rivales (dorsales) lo presionan a menos de 5 m. */
  presion: { lado: 'local' | 'visitante'; dorsal: number; rivales: number; presionan: number[] } | null
}

export interface JugadorSeguido {
  nombre: string
  portero: boolean
  jugador_id: number | null
}

/** `GET /api/partidos/{id}/seguimiento` (ADR 0020): vacío y con `aviso` si el partido no tiene. */
export interface Seguimiento {
  jugadores: { local: Record<string, JugadorSeguido>; visitante: Record<string, JugadorSeguido> }
  /** Por periodo, `[inicio, fin]` en segundos de juego. */
  periodos: Record<string, [number, number]>
  fotogramas: FotogramaSeguimiento[]
}

/** Dónde se colocó una selección en una fase: `[dorsal, x, y, fotogramas]` y su dibujo («4-4-2»). */
export interface ColocacionFase {
  jugadores: [number, number, number, number][]
  dibujo: string | null
  fotogramas: number
}

/** `GET /api/partidos/{id}/colocacion` (ADR 0020). */
export interface Colocacion {
  jugadores: Seguimiento['jugadores']
  local: { con: ColocacionFase; sin: ColocacionFase }
  visitante: { con: ColocacionFase; sin: ColocacionFase }
}

/** Una presión destacada (`GET /api/partidos/{id}/presiones`): 3 o más sobre quien lleva el balón. */
export interface PresionDestacada {
  presiona: 'local' | 'visitante'
  periodo: number
  desde: number
  hasta: number
  jugadores: number
  dorsales: number[]
  nombres: (string | null)[]
  recupera: boolean
}

/** Lo que corrió un jugador (`GET /api/partidos/{id}/fisico`, ADR 0020). */
export interface FisicoJugador {
  lado: 'local' | 'visitante'
  dorsal: number
  nombre: string | null
  jugador_id: number | null
  portero: boolean
  /** km */
  distancia: number
  /** km/h */
  punta: number
  sprints: number
}

/** Un jugador en el seguimiento (`GET /api/partidos/{id}/jugadores/{jid}/seguimiento`). */
export interface SeguimientoDeJugador {
  lado: 'local' | 'visitante'
  dorsal: number
  nombre: string
  /** % de sus fotogramas en cada celda de 24 × 16, en sus coordenadas. */
  calor: { fotogramas: number; celdas: [number, number, number][] }
  fisico: { distancia: number; punta: number; sprints: number } | null
}

/** Un tiro del partido (`GET /api/partidos/{id}/tiros`), sin la tanda de penaltis. */
export interface TiroDePartido {
  periodo: number
  minuto: number
  segundo: number
  seleccion: string
  jugador: string | null
  /** El `player_nickname` de StatsBomb («Nico Williams»), o `null`. */
  apodo: string | null
  /** Campo de 120 × 80 de StatsBomb; cada selección ataca hacia x = 120. */
  x: number | null
  y: number | null
  /** El de StatsBomb; `null` si no lo da (Wyscout). */
  xg: number | null
  /** El del modelo propio de TacticFox (ADR 0017); `null` si no hay modelo. */
  xg_propio?: number | null
  /** De dónde sale el xG que se usa si no se elige: `statsbomb`, `propio` o `null`. */
  fuente_xg?: 'statsbomb' | 'propio' | null
  resultado: string | null
  es_gol: boolean
  penalti: boolean
}

/**
 * Un jugador del ranking de xT (`GET /api/partidos/{id}/xt-jugadores`): los 5 con más xT de
 * cada selección, la local primero y cada grupo de más a menos.
 */
export interface XtDeJugador {
  jugador_id: number
  jugador: string
  apodo: string | null
  seleccion_id: number
  /** Nombre en Gold, en inglés (`Spain`). */
  seleccion: string
  xt: number
  acciones: number
  /** `null` si no fue titular. */
  dorsal: number | null
}

/** Lo que se pinta en el mapa de un jugador; son las claves de `acciones_por_tipo`. */
export type TipoAccion =
  | 'pase'
  | 'tiro'
  | 'regate'
  | 'recuperacion'
  | 'intercepcion'
  | 'presion'
  | 'falta'

/** Una acción de un jugador, en el campo de 120 × 80 (siempre ataca hacia x = 120). */
export interface AccionDeJugador {
  tipo: TipoAccion
  periodo: number
  minuto: number
  segundo: number
  x: number
  y: number
  /** Dónde acaba un pase. */
  fin_x: number | null
  fin_y: number | null
  xg: number | null
  /** En un pase, `null` es completado; en un tiro, `Goal`, `Saved`… */
  resultado: string | null
}

/** Las cifras de un jugador en un partido (`estadisticas_jugadores`). */
export interface EstadisticasJugador {
  pases: number
  pases_completados: number
  pases_ultimo_tercio: number
  tiros: number
  tiros_a_puerta: number
  goles: number
  /** Nulo si tiró y ningún tiro trae xG (Wyscout sin modelo propio). */
  xg: number | null
  /** `propio` si algún tiro usa el xG del modelo de TacticFox (ADR 0017). */
  fuente_xg?: 'statsbomb' | 'propio' | null
  regates_completados: number
  recuperaciones: number
  intercepciones: number
  presiones: number
  faltas_cometidas: number
  faltas_recibidas: number
}

/** Un jugador en un partido (`GET /api/partidos/{id}/jugadores/{jugador_id}`). */
export interface JugadorEnPartido {
  jugador_id: number
  jugador: string
  apodo: string | null
  seleccion_id: number
  /** Nombre en Gold, en inglés (`Spain`). */
  seleccion: string
  titular: boolean
  /** `null` si Gold no lo trae. */
  dorsal: number | null
  minutos: number
  estadisticas: EstadisticasJugador
  /** `null` si no tiene acciones con xT en el partido. */
  xt: { xt: number; acciones: number } | null
  acciones: AccionDeJugador[]
  acciones_por_tipo: Record<TipoAccion, number>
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
  /** Media de cada rasgo entre todas las selecciones del torneo. */
  media_torneo: RasgosEstilo
  /** Mínimo y máximo de cada rasgo en el torneo: solo para dibujar el radar. */
  rango_torneo: { [R in keyof RasgosEstilo]: { min: number | null; max: number | null } }
}

export interface RasgosEstilo {
  ppda: number | null
  altura_recuperacion: number | null
  field_tilt: number | null
  pases: number | null
}

/** Una selección en todo el torneo (`GET /api/torneo/ranking`, ya calculado en Gold). */
export interface FilaRanking {
  seleccion_id: number
  /** Nombre en Gold, en inglés (`Spain`). */
  seleccion: string
  /** Partidos con eventos en Gold. */
  partidos: number
  goles: number
  /** `null` si aún no ha jugado (también en el resto de medias). */
  xg_por_partido: number | null
  tiros_por_partido: number | null
  ppda: number | null
  /** De 0 a 100. */
  field_tilt: number | null
  /** De 0 a 100. */
  acierto_pase: number | null
}

/** Un máximo goleador del torneo (`GET /api/torneo/goleadores`). */
export interface Goleador {
  jugador_id: number
  jugador: string
  apodo: string | null
  seleccion_id: number
  seleccion: string
  /** `null` si Gold no lo trae. */
  dorsal: number | null
  goles: number
  /** xG de todos sus tiros, sin la tanda de penaltis. */
  xg: number
  tiros: number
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
  /** Id del evento en Gold: con él se pide su foto 360. `null`/ausente si el origen no lo trae. */
  evento_id?: string | null
  /** En un `Substitution`, quien entra (`jugador` es quien sale). */
  entra?: string | null
}

/** Tipos de alerta que el Vestuario trata de forma propia (el resto se pintan en genérico). */
export type TipoAlerta = 'amenaza_sostenida'

/** `datos` de `amenaza_sostenida` (ADR 0008), tal cual los emite el Observador. */
export interface DatosAmenazaSostenida {
  /** Suma de xT de la selección en la ventana. */
  xt: number
  desde_minuto: number
  hasta_minuto: number
  acciones: number
}

export interface Alerta {
  minuto: number
  segundo: number
  tipo: string
  seleccion: string
  descripcion: string
  datos: Record<string, unknown>
  /** La parte (1-4). Opcional: los datos anteriores al 25/12 no la traen. */
  periodo?: number | null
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
  alerta: Pick<Alerta, 'minuto' | 'segundo' | 'tipo' | 'seleccion' | 'periodo'>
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

/** Un partido de `GET /api/directo` (ADR 0015): el partido con su estado y su minuto. */
export interface PartidoDirecto extends Partido {
  fixture_id: number
  /** Estado de API-Football: `1H`, `HT`, `2H`, `ET`, `FT`... */
  estado: string
  minuto: number | null
  /** Última lectura, en ISO 8601. */
  actualizado: string
}

/** Las claves de las estadísticas del directo que enseña la página. */
export type ClaveEstadistica = 'tiros' | 'tiros_a_puerta' | 'posesion' | 'corners'

/** Mensaje `estadisticas` del flujo: totales acumulados de una lectura, por selección. */
export interface EstadisticasDirecto {
  minuto: number
  segundo: number
  periodo: number
  por_seleccion: Record<string, Partial<Record<ClaveEstadistica | string, number>>>
}

/** Mensaje `estado` del flujo: en cada lectura. */
export interface EstadoDirecto {
  estado: string
  minuto: number | null
}

export interface ManejadoresDirecto {
  alEstado: (estado: EstadoDirecto) => void
  alEstadisticas: (estadisticas: EstadisticasDirecto) => void
  alAlerta: (alerta: Alerta) => void
  alExplicacion: (explicacion: ExplicacionReplay) => void
  /** El flujo se ha cerrado: `completo` si llegó al fin (estado final), `false` si se cortó. */
  alCerrar: (completo: boolean) => void
}

/**
 * El informe del partido por secciones (`GET /api/partidos/{id}/informe/datos`), cada una con
 * su fuente. Todo viene de Gold: el front no calcula nada.
 */
export interface InformeDatos {
  /** La cabecera: selecciones y marcador. */
  partido: Consulta<Partido>
  resumen: Consulta<ResumenSeleccion[]>
  /** Las alertas del Observador, en el orden en que ocurren. */
  momentos: Consulta<Alerta[]>
  /** Los 3 con más xT de cada selección (la local primero). */
  jugadores: Consulta<XtDeJugador[]>
  tramos: Consulta<MetricaTramo[]>
  /** El Markdown del informe, para la descarga. Vacío si aún no se ha generado. */
  texto: Consulta<string>
}

export interface ClienteApi {
  /** Los partidos del torneo (`origen` de `?torneo=`; la Euro si no se dice). */
  partidos(torneo?: string): Promise<Consulta<Partido[]>>
  partido(id: number): Promise<Consulta<Partido>>
  metricas(id: number): Promise<Metricas>
  redPases(id: number, seleccion: string): Promise<Consulta<RedPases>>
  tiros(id: number): Promise<Consulta<TiroDePartido[]>>
  xtJugadores(id: number): Promise<Consulta<XtDeJugador[]>>
  xtZonas(id: number): Promise<Consulta<XtZonas>>
  seguimiento(id: number, periodo: number, desde: number, hasta: number): Promise<Consulta<Seguimiento> | null>
  colocacion(id: number, periodo: number, desde: number, hasta: number): Promise<Consulta<Colocacion> | null>
  presiones(id: number): Promise<Consulta<PresionDestacada[]> | null>
  fisico(id: number): Promise<Consulta<FisicoJugador[]> | null>
  seguimientoDeJugador(id: number, jugadorId: number): Promise<Consulta<SeguimientoDeJugador | null> | null>
  jugador(id: number, jugadorId: number): Promise<Consulta<JugadorEnPartido>>
  /** La foto 360 de un evento; `null` si ese evento no tiene (no es un error). */
  foto360(id: number, eventoId: string): Promise<Consulta<Foto360> | null>
  /** Rivales superados del partido; `null` si el partido no tiene esos datos. */
  rivalesSuperados(id: number): Promise<Consulta<RivalesSuperados> | null>
  /** Presión al recibir del partido; `null` si el partido no tiene esos datos. */
  presionAlRecibir(id: number): Promise<Consulta<PresionAlRecibir> | null>
  /** Devuelve la función que detiene el replay. */
  replay(id: number, opciones: OpcionesReplay, manejadores: ManejadoresReplay): () => void
  /** Los partidos en directo y grabados (ADR 0015); en la demo estática, ninguno. */
  directo(): Promise<Consulta<PartidoDirecto[]>>
  /** Sigue un partido en directo; devuelve la función que corta el flujo. */
  flujoDirecto(id: number, manejadores: ManejadoresDirecto): () => void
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
  /** El informe por secciones, sin Markdown que pintar. `null` si aún no hay datos. */
  informeDatos(id: number): Promise<InformeDatos | null>
  /** Markdown del informe de selección (nombre en Gold o id). Vacío si aún no hay datos. */
  informeSeleccion(seleccion: string, torneo?: string): Promise<string>
  /** Markdown de «Preparar rival». Vacío si aún no hay datos. */
  prepararRival(seleccion: string, torneo?: string): Promise<string>
  /** `null` si aún no se han calculado los estilos de juego. */
  estilo(seleccion: string, torneo?: string): Promise<Consulta<EstiloJuego> | null>
  /** Una fila por selección con sus cifras de todo el torneo. */
  rankingTorneo(torneo?: string): Promise<Consulta<FilaRanking[]>>
  /** Los máximos goleadores del torneo (10), de más a menos goles. */
  goleadoresTorneo(torneo?: string): Promise<Consulta<Goleador[]>>
  /**
   * Sube un partido (ADR 0010) y devuelve su id. Si el servidor lo rechaza (422), el error
   * lleva su motivo. En la demo estática no hay servidor y rechaza siempre.
   */
  subirPartido(subida: SubidaPartido): Promise<number>
  /** Comprueba los ficheros antes de subirlos; rechaza con el motivo si no valen. */
  comprobarPartido(ficheros: FicherosComprobar): Promise<ComprobacionPartido>
  /** Los partidos que ha subido el usuario; en la demo estática, ninguno. */
  listarSubidos(): Promise<Consulta<Partido[]>>
  /** Borra un partido subido. */
  borrarSubido(id: number): Promise<void>
}
