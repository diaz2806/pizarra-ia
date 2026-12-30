/** La API de mentira, con los datos que genera `scripts/generar_mocks.py`. */
import type {
  Alerta,
  ClienteApi,
  ComprobacionPartido,
  Consulta,
  EstiloJuego,
  EventoReplay,
  FilaRanking,
  Foto360,
  Goleador,
  InformeDatos,
  JugadorEnPartido,
  Metricas,
  Partido,
  PartidoDirecto,
  PresionAlRecibir,
  RedPases,
  PasoAnalista,
  Respuesta,
  RivalesSuperados,
  TiroDePartido,
  XtDeJugador,
  XtZonas,
  Seguimiento,
  FotogramaSeguimiento,
  PosicionSeguida,
  Colocacion,
  ColocacionFase,
  SeguimientoDeJugador,
} from '../api/tipos'
import { NoEncontrado, SinConexion } from '../api/errores'
import comprobarJson from './datos/comprobar.json'
import copaAmericaJson from './datos/copa-america.json'
import partidoTandaJson from './datos/partido-tanda.json'
import partidosJson from './datos/partidos.json'
import seleccionesJson from './datos/selecciones.json'
import subidoClubesJson from './datos/subido-clubes.json'
import subidosJson from './datos/subidos.json'
import subidoWyscoutJson from './datos/subido-wyscout.json'

const FINAL = 3943043
const partidos = partidosJson as unknown as Consulta<Partido[]>
/** La final de la Copa América de ejemplo (`datos/copa-america.json`). */
const FINAL_COPA = 3943204

/** Sustituye nombres de selección en cualquier lugar de unos datos de ejemplo. */
function cambiarNombres<T>(valor: T, cambios: [string, string][]): T {
  let texto = JSON.stringify(valor)
  for (const [antes, despues] of cambios) texto = texto.split(antes).join(despues)
  return JSON.parse(texto) as T
}

/** Copa América 2024 de ejemplo (ADR 0016): la final, el tercer puesto, las semifinales y los cuartos. */
const copaAmerica = copaAmericaJson as unknown as {
  partidos: Consulta<Partido[]>
  ranking: Consulta<FilaRanking[]>
  goleadores: Consulta<Goleador[]>
}

/** Milisegundos que tarda el Analista de mentira. */
const ESPERA_EXPLICACION = 1200
/** Las alertas de este tipo salen «sin verificar», como muestra del sello rojo. */
const TIPO_RECHAZADO = 'cambio_sistema'

const FALLA_UNA_VEZ = 'pizarra:falla-una-vez'
const CARGA_LENTA = 'pizarra:carga-lenta'
/** Como `FALLA_UNA_VEZ`, pero con el error de red: la API no responde hasta que se quita la marca. */
const SIN_CONEXION = 'pizarra:sin-conexion'

type MensajeReplay =
  | { evento: 'evento'; datos: EventoReplay }
  | { evento: 'alerta'; datos: Alerta }

function soloLaFinal(id: number) {
  // El partido subido de ejemplo es la final con otro id.
  // El directo de ejemplo responde al chat con los guiones de la final.
  if (id !== FINAL && id !== ID_SUBIDO && id !== ID_DIRECTO) throw new NoEncontrado('Los datos de ejemplo solo incluyen la final')
}

async function respuestas(id: number) {
  soloLaFinal(id)
  const { default: datos } = await import('./datos/respuestas.json')
  // `rechazada`: una explicación con una cifra sin respaldo, que el Crítico rechaza.
  return datos as unknown as {
    explicar: Respuesta
    /** Una explicación por alerta del replay, con la clave `tipo@minuto:segundo`. */
    explicaciones: Record<string, Respuesta>
    pregunta: Respuesta
    /** Una respuesta por pregunta propuesta del chat. */
    preguntas: Record<string, Respuesta>
    rechazada: Respuesta
  }
}

/** La explicación guion de esa alerta; si no hay (una alerta de otro partido), la genérica. */
function explicacionDe(
  { explicar, explicaciones }: Awaited<ReturnType<typeof respuestas>>,
  alerta: { tipo: string; minuto: number; segundo: number },
): Respuesta {
  return explicaciones[`${alerta.tipo}@${alerta.minuto}:${alerta.segundo}`] ?? explicar
}

/** Las marcas de prueba de `captura.mjs`: fallar una vez o no responder nunca. */
async function marcasDePrueba(recurso: string) {
  if (sessionStorage.getItem(SIN_CONEXION) === recurso) throw new SinConexion('La API no responde')
  if (sessionStorage.getItem(FALLA_UNA_VEZ) === recurso) throw new Error('Fallo de prueba')
  if (sessionStorage.getItem(CARGA_LENTA) === recurso) await new Promise<never>(() => {})
}

/**
 * España e Inglaterra: el resto de selecciones enseña el estado vacío. Todo sale de
 * `selecciones.json` (`scripts/generar_mocks.py`, con las funciones de la API y el LLM falso).
 * Lo que la fixture no da se calcula sobre lo que hay: `media_torneo` y `rango_torneo` son de
 * las dos selecciones de la final (no de las 24), `partidos` es 1 y `similares` va vacío.
 */
const DATOS_SELECCION = seleccionesJson as unknown as Record<
  string,
  { informe: string; rival: string; estilo: Consulta<EstiloJuego> }
>

/** El partido subido de ejemplo: abrirlo enseña las pantallas de la final. */
const ID_SUBIDO = 2_000_000_001
const subidos: Consulta<Partido[]> = {
  datos: [...(subidosJson as unknown as Consulta<Partido[]>).datos],
  fuente: (subidosJson as unknown as Consulta<Partido[]>).fuente,
}
/** Lo que tarda la subida de mentira (las fases de la página son orientativas). */
const ESPERA_SUBIDA = 2400

/**
 * Datos 360 de ejemplo (ADR 0018). La fixture de la final no trae fotos 360, así que se
 * inventan con el código, con una semilla por evento: son una muestra del formato, no
 * posiciones reales. Con la API real o la demo salen de `gold.foto_360`.
 */
const idDeEjemplo = (posicion: number) => `ejemplo-${posicion}`
/** Si la dirección pide el seguimiento de ejemplo (`?seguimiento`). */
function conSeguimiento(): boolean {
  return typeof location !== 'undefined' && new URLSearchParams(location.search).has('seguimiento')
}

/** La colocación media del seguimiento de ejemplo: el local siempre «con balón». */
function colocacionDeEjemplo(seguimiento: Consulta<Seguimiento>): Consulta<Colocacion> {
  const fotogramas = seguimiento.datos.fotogramas
  const medias = (lado: 'local' | 'visitante'): ColocacionFase => {
    const suma = new Map<number, [number, number, number]>()
    for (const f of fotogramas)
      for (const [d, x, y] of f[lado]) {
        const s = suma.get(d) ?? [0, 0, 0]
        suma.set(d, [s[0] + x, s[1] + y, s[2] + 1])
      }
    return {
      jugadores: [...suma].map(([d, [x, y, n]]) => [d, Math.round((x / n) * 100) / 100, Math.round((y / n) * 100) / 100, n]),
      dibujo: '4-3-3',
      fotogramas: fotogramas.length,
    }
  }
  const vacia: ColocacionFase = { jugadores: [], dibujo: null, fotogramas: 0 }
  return {
    datos: {
      jugadores: seguimiento.datos.jugadores,
      local: { con: medias('local'), sin: vacia },
      visitante: { con: vacia, sin: medias('visitante') },
    },
    fuente: { ...seguimiento.fuente },
  }
}

/** Los onces de la final, para el seguimiento de ejemplo (dorsal, nombre). */
const ONCE_ESPANA: [number, string][] = [
  [23, 'Unai Simón'], [2, 'Dani Carvajal'], [3, 'Robin Le Normand'], [14, 'Aymeric Laporte'], [24, 'Marc Cucurella'],
  [16, 'Rodri'], [8, 'Fabián Ruiz'], [10, 'Dani Olmo'], [19, 'Lamine Yamal'], [7, 'Álvaro Morata'], [17, 'Nico Williams'],
]
const ONCE_INGLATERRA: [number, string][] = [
  [1, 'Jordan Pickford'], [2, 'Kyle Walker'], [5, 'John Stones'], [6, 'Marc Guéhi'], [12, 'Kieran Trippier'],
  [4, 'Declan Rice'], [26, 'Kobbie Mainoo'], [10, 'Jude Bellingham'], [7, 'Bukayo Saka'], [9, 'Harry Kane'], [11, 'Phil Foden'],
]
/** Un 4-3-3 en las coordenadas propias (portero, defensas, medios, delanteros). */
const DIBUJO: [number, number][] = [
  [6, 40], [26, 70], [24, 52], [24, 28], [26, 10], [42, 40], [48, 58], [48, 22], [64, 68], [68, 40], [64, 12],
]

/**
 * Seguimiento de ejemplo de la final (ADR 0020), a 5 fotogramas por segundo: un balón que
 * recorre el campo y los dos onces que se mueven en bloque con él. No es el partido real;
 * solo sirve para ver la vista sin los datos de PFF.
 */
function seguimientoDeEjemplo(periodo: number, desde: number, hasta: number): Consulta<Seguimiento> {
  const inicio = periodo === 1 ? 0 : 2700
  const fin = periodo === 1 ? 2820 : 5700
  const fotogramas: FotogramaSeguimiento[] = []
  for (let t = Math.max(desde, inicio); t <= Math.min(hasta, fin); t = Math.round((t + 0.2) * 10) / 10) {
    const bx = 60 + 38 * Math.sin(t / 23)
    const by = 40 + 24 * Math.sin(t / 17)
    const once = (lista: [number, string][], balonX: number, fase: number) =>
      lista.map(([dorsal], i): PosicionSeguida => {
        const [x, y] = DIBUJO[i]!
        const empuje = i === 0 ? 0.1 : 0.4
        return [
          dorsal,
          Math.round((x + (balonX - 60) * empuje + 2 * Math.sin(t / 3 + i + fase)) * 100) / 100,
          Math.round((y + (by - 40) * 0.25 + 2 * Math.cos(t / 4 + i + fase)) * 100) / 100,
        ]
      })
    const local = once(ONCE_ESPANA, bx, 0)
    const visitante = once(ONCE_INGLATERRA, 120 - bx, 2)
    const forma = (jugadores: PosicionSeguida[]) => {
      const campo = jugadores.slice(1)
      const xs = campo.map((j) => j[1]).sort((a, b) => a - b)
      const ys = campo.map((j) => j[2])
      return {
        largo: ((xs[xs.length - 1]! - xs[0]!) * 105) / 120,
        ancho: ((Math.max(...ys) - Math.min(...ys)) * 68) / 80,
        linea: ((xs.slice(0, 4).reduce((a, b) => a + b, 0) / 4) * 105) / 120,
        x_min: xs[0]!,
        x_max: xs[xs.length - 1]!,
        y_min: Math.min(...ys),
        y_max: Math.max(...ys),
      }
    }
    fotogramas.push({
      t,
      periodo,
      balon: [Math.round(bx * 100) / 100, Math.round(by * 100) / 100],
      local,
      visitante,
      forma: { local: forma(local), visitante: forma(visitante) },
      lineas: {
        local: [local.slice(1, 5), local.slice(5, 8), local.slice(8)].map((l) => l.map((j) => j[0])),
        visitante: [visitante.slice(1, 5), visitante.slice(5, 8), visitante.slice(8)].map((l) => l.map((j) => j[0])),
      },
      // El 9 de Inglaterra presiona al de España más cercano al balón (de ejemplo).
      presion: { lado: 'local', dorsal: 16, rivales: 2, presionan: [9, 10] },
    })
  }
  const jugadores = (lista: [number, string][]) =>
    Object.fromEntries(lista.map(([dorsal, nombre], i) => [String(dorsal), { nombre, portero: i === 0, jugador_id: null }]))
  return {
    datos: {
      jugadores: { local: jugadores(ONCE_ESPANA), visitante: jugadores(ONCE_INGLATERRA) },
      periodos: { '1': [0, 2820], '2': [2700, 5700] },
      fotogramas,
    },
    fuente: { tabla: 'gold.seguimiento, gold.seguimiento_jugador', filtros: { partido_id: FINAL, periodo, desde, hasta } },
  }
}

/** Cada séptimo evento no tiene foto (fuera de plano): así se ve el aviso «sin imagen 360». */
const SIN_FOTO_CADA = 7

function semilla(n: number) {
  let s = (n + 1) * 2654435761
  return () => {
    s = (s ^ (s >>> 15)) * 2246822519
    s = (s ^ (s >>> 13)) * 3266489917
    return (((s ^ (s >>> 16)) >>> 0) % 10_000) / 10_000
  }
}

function foto360DeEjemplo(
  mensajes: MensajeReplay[],
  eventoId: string,
): Consulta<Foto360> | null {
  const posicion = Number(eventoId.replace('ejemplo-', ''))
  const mensaje = mensajes[posicion]
  if (mensaje?.evento !== 'evento' || posicion % SIN_FOTO_CADA === 3) return null
  const e = mensaje.datos
  if (e.x === null || e.y === null) return null
  const azar = semilla(posicion)
  const bx = e.x
  const jugadores: Foto360['jugadores'] = [
    { companero: true, actor: true, portero: false, x: e.x, y: e.y, nombre: e.jugador },
  ]
  // Diez compañeros y diez rivales en bloque alrededor del balón (la selección ataca hacia x = 120).
  const lineas = [-26, -12, 0, 14]
  for (let k = 0; k < 10; k += 1) {
    const linea = lineas[k % 4]!
    jugadores.push({
      companero: true,
      actor: false,
      portero: false,
      x: Math.min(112 - azar() * 8, Math.max(2, bx + linea + (azar() - 0.5) * 8)),
      y: 6 + ((k * 9 + 5) % 68) + (azar() - 0.5) * 5,
    })
  }
  for (let k = 0; k < 10; k += 1) {
    const linea = lineas[k % 4]!
    jugadores.push({
      companero: false,
      actor: false,
      portero: false,
      x: Math.min(112 - azar() * 8, Math.max(2, bx + 22 - linea * 0.8 + (azar() - 0.5) * 8)),
      y: 6 + ((k * 7 + 11) % 68) + (azar() - 0.5) * 5,
    })
  }
  jugadores.push({ companero: true, actor: false, portero: true, x: 5, y: 40, nombre: e.seleccion === 'England' ? 'Pickford' : 'Unai Simón' })
  jugadores.push({ companero: false, actor: false, portero: true, x: 115, y: 40, nombre: e.seleccion === 'England' ? 'Unai Simón' : 'Pickford' })
  const izquierda = (y: number) => bx - 40 + (y / 80) * 18
  const derecha = (y: number) => bx + 40 - (y / 80) * 18
  const visibles = jugadores.filter((j) => j.x >= izquierda(j.y) && j.x <= derecha(j.y))
  const area: [number, number][] = [
    [izquierda(0), 0],
    [derecha(0), 0],
    [derecha(80), 80],
    [izquierda(80), 80],
  ]
  const final = partidos.datos.find((partido) => partido.id === FINAL)
  const [local, visitante] = [final?.local_id ?? 0, final?.visitante_id ?? 0]
  return {
    datos: {
      evento_id: eventoId,
      periodo: e.periodo,
      minuto: e.minuto,
      segundo: e.segundo,
      tipo: e.tipo,
      seleccion_id: e.seleccion === 'England' ? visitante : local,
      seleccion: e.seleccion,
      jugadores: visibles,
      area_visible: area,
    },
    fuente: {
      tabla: 'gold.foto_360, gold.area_visible_360, gold.evento',
      filtros: { partido_id: FINAL, evento_id: eventoId },
    },
  }
}

type JugadoresDeEjemplo = Record<string, Consulta<JugadorEnPartido>>

const fuente360 = (...tablas: string[]) => ({
  tabla: tablas.join(', '),
  filtros: { partido_id: FINAL },
})

/** Cifras de ejemplo: salen del número de pases de cada jugador y de su id, no de los datos. */
function rivalesDeEjemplo(todos: JugadoresDeEjemplo): Consulta<RivalesSuperados> {
  const jugadores = Object.values(todos)
    .map(({ datos: j }) => {
      const pases = Math.round(j.estadisticas.pases_completados * 0.8)
      const rivales = Math.round(pases * (0.6 + (j.jugador_id % 9) / 10))
      return {
        jugador_id: j.jugador_id,
        jugador: j.jugador,
        apodo: j.apodo,
        seleccion_id: j.seleccion_id,
        seleccion: j.seleccion,
        pases,
        rivales_superados: rivales,
        por_pase: pases ? Math.round((rivales / pases) * 100) / 100 : null,
      }
    })
    .sort((a, b) => b.rivales_superados - a.rivales_superados)
  const selecciones = [...new Set(jugadores.map((j) => j.seleccion_id))].map((ident) => {
    const suyos = jugadores.filter((j) => j.seleccion_id === ident)
    const pases = suyos.reduce((suma, j) => suma + j.pases, 0)
    const rivales = suyos.reduce((suma, j) => suma + j.rivales_superados, 0)
    return {
      seleccion_id: ident,
      seleccion: suyos[0]!.seleccion,
      pases,
      rivales_superados: rivales,
      por_pase: pases ? Math.round((rivales / pases) * 100) / 100 : null,
    }
  })
  return {
    datos: { selecciones, jugadores },
    fuente: fuente360('gold.rivales_superados_seleccion', 'gold.rivales_superados_jugador'),
  }
}

function presionDeEjemplo(todos: JugadoresDeEjemplo): Consulta<PresionAlRecibir> {
  const jugadores = Object.values(todos)
    .filter(({ datos: j }) => j.estadisticas.pases_completados > 0)
    .map(({ datos: j }) => ({
      jugador_id: j.jugador_id,
      jugador: j.jugador,
      apodo: j.apodo,
      seleccion_id: j.seleccion_id,
      seleccion: j.seleccion,
      recepciones: Math.round(j.estadisticas.pases_completados * 0.7) + 1,
      presion_media: Math.round((0.8 + (j.jugador_id % 11) / 8) * 100) / 100,
    }))
    .sort((a, b) => b.presion_media - a.presion_media)
  const recepciones = jugadores.reduce((suma, j) => suma + j.recepciones, 0)
  const media = (filas: typeof jugadores) => {
    const total = filas.reduce((suma, j) => suma + j.recepciones, 0)
    return {
      recepciones: total,
      presion_media: total
        ? Math.round((filas.reduce((s, j) => s + j.recepciones * j.presion_media, 0) / total) * 100) / 100
        : null,
    }
  }
  const selecciones = [...new Set(jugadores.map((j) => j.seleccion_id))].map((ident) => {
    const suyos = jugadores.filter((j) => j.seleccion_id === ident)
    return { seleccion_id: ident, seleccion: suyos[0]!.seleccion, ...media(suyos) }
  })
  return {
    datos: { partido: { ...media(jugadores), recepciones }, selecciones, jugadores },
    fuente: fuente360('gold.presion_recibir_jugador'),
  }
}

/**
 * Un directo de ejemplo (ADR 0015): un partido de clubes inventados a mitad, y otro ya grabado
 * (el partido de clubes de `subido-clubes.json`, que se abre con el replay de siempre).
 */
const DIRECTO_LOCAL = 'Deportivo Aurora'
const DIRECTO_VISITANTE = 'Racing Marea'
const DIRECTO_MINUTO = 63
const ID_DIRECTO = 2_100_000_001
const DIRECTOS: PartidoDirecto[] = [
  {
    id: ID_DIRECTO,
    fecha: '2026-12-27',
    fase: 'Liga',
    local_id: 1_600_000_772,
    visitante_id: 1_600_000_768,
    goles_local: 1,
    goles_visitante: 0,
    local: DIRECTO_LOCAL,
    visitante: DIRECTO_VISITANTE,
    origen: 'directo',
    fixture_id: 1_000_001,
    estado: '2H',
    minuto: DIRECTO_MINUTO,
    actualizado: '2026-12-27T20:33:00',
  },
  {
    id: 2_000_000_002, // el partido de clubes subido de ejemplo (`ID_SUBIDO_CLUBES`)
    fecha: '2026-12-20',
    fase: 'Liga',
    local_id: 1_600_000_768,
    visitante_id: 1_600_000_772,
    goles_local: 2,
    goles_visitante: 1,
    local: DIRECTO_VISITANTE,
    visitante: DIRECTO_LOCAL,
    origen: 'directo',
    fixture_id: 1_000_000,
    estado: 'FT',
    minuto: 90,
    actualizado: '2026-12-20T21:52:00',
  },
]
const ALERTAS_DIRECTO: Alerta[] = [
  {
    minuto: 41,
    segundo: 0,
    periodo: 1,
    tipo: 'gol',
    seleccion: DIRECTO_LOCAL,
    descripcion: `Gol de ${DIRECTO_LOCAL}`,
    datos: { jugador: 'Marcos Vidal' },
  },
  {
    minuto: 58,
    segundo: 0,
    periodo: 2,
    tipo: 'asedio_directo',
    seleccion: DIRECTO_LOCAL,
    descripcion: `${DIRECTO_LOCAL} asedia: 3 córners y 2 tiros a puerta en 10 minutos`,
    datos: { corners_inicio: 3, corners_fin: 6, tiros_a_puerta_inicio: 2, tiros_a_puerta_fin: 4 },
  },
]
const EXPLICACIONES_DIRECTO: Record<string, string> = {
  gol: 'Deportivo Aurora se adelantó en el 42\'. Es una respuesta de ejemplo, sin conexión con el Analista.',
  asedio_directo:
    'Deportivo Aurora pasó de 3 a 6 córners y de 2 a 4 tiros a puerta entre el 49\' y el 59\': empuja a Racing Marea contra su área.',
}

const clienteBase: ClienteApi = {
  async subirPartido({ local, visitante }) {
    // Marcas de `captura.mjs`: rechazar con el motivo del servidor, o no acabar nunca.
    if (sessionStorage.getItem(FALLA_UNA_VEZ) === 'subida')
      throw new Error(
        'El fichero de eventos no es de StatsBomb: falta el campo «period» en el evento 3. ' +
          'Mira docs/formato-mi-partido.md.',
      )
    if (sessionStorage.getItem(CARGA_LENTA) === 'subida') await new Promise<never>(() => {})
    await new Promise((resolver) => setTimeout(resolver, ESPERA_SUBIDA))
    if (!subidos.datos.some((partido) => partido.id === ID_SUBIDO)) {
      const [ejemplo] = (subidosJson as unknown as Consulta<Partido[]>).datos
      subidos.datos.push({ ...ejemplo!, local: local || ejemplo!.local, visitante: visitante || ejemplo!.visitante })
    }
    return ID_SUBIDO
  },

  async comprobarPartido({ alineaciones, partido }) {
    // Con las marcas de `captura.mjs` se puede ver un fichero rechazado; si no, uno válido de StatsBomb.
    if (sessionStorage.getItem(FALLA_UNA_VEZ) === 'comprobar')
      throw new Error('El fichero no es de ningún formato conocido: se esperaban los eventos de StatsBomb o de Wyscout (v2).')
    // `comprobar_subido` sobre las fixtures de StatsBomb y de Wyscout (generar_mocks.py).
    const wyscout = !alineaciones && !!partido
    const comprobadas = comprobarJson as unknown as Record<'statsbomb' | 'wyscout', ComprobacionPartido>
    return wyscout ? comprobadas.wyscout : comprobadas.statsbomb
  },

  async listarSubidos() {
    await marcasDePrueba('subidos')
    return subidos
  },

  async borrarSubido(id) {
    const posicion = subidos.datos.findIndex((partido) => partido.id === id)
    if (posicion < 0) throw new Error('No existe ese partido subido.')
    subidos.datos.splice(posicion, 1)
  },

  async partidos(torneo) {
    await marcasDePrueba('partidos')
    return torneo === 'copa_america2024' ? copaAmerica.partidos : partidos
  },

  async partido(id) {
    await marcasDePrueba('partido')
    const datos = [...partidos.datos, ...copaAmerica.partidos.datos, ...subidos.datos].find(
      (partido) => partido.id === id,
    )
    if (!datos) throw new NoEncontrado(`No existe el partido ${id}`)
    return { datos, fuente: { ...partidos.fuente, filtros: { id } } }
  },

  async metricas(id) {
    if (id === FINAL_COPA) {
      // Ilustrativo: la forma de las métricas de la final de la Euro con Argentina y Colombia.
      await marcasDePrueba('metricas')
      const { default: datos } = await import('./datos/metricas.json')
      return conPartidoId(
        cambiarNombres(datos as unknown as Metricas, [
          ['Spain', 'Argentina'],
          ['England', 'Colombia'],
        ]),
        FINAL_COPA,
      )
    }
    soloLaFinal(id)
    await marcasDePrueba('metricas')
    return (await import('./datos/metricas.json')).default as unknown as Metricas
  },

  async redPases(id, seleccion) {
    soloLaFinal(id)
    await marcasDePrueba('red-pases')
    const { default: datos } = await import('./datos/red-pases.json')
    const redes = datos as unknown as Record<string, Consulta<RedPases>>
    const red = redes[seleccion]
    if (!red) throw new Error(`No existe la selección ${seleccion}`)
    return red
  },

  async tiros(id) {
    if (id === FINAL_COPA) {
      // El gol de la final de la Copa América (Lautaro Martínez, 112', prórroga).
      await marcasDePrueba('tiros')
      const gol: TiroDePartido = {
        periodo: 4,
        minuto: 112,
        segundo: 0,
        seleccion: 'Argentina',
        jugador: 'Lautaro Javier Martínez',
        apodo: 'Lautaro Martínez',
        x: 108,
        y: 36,
        xg: 0.35,
        resultado: 'Goal',
        es_gol: true,
        penalti: false,
      }
      return {
        datos: [gol],
        fuente: { tabla: 'gold.evento', filtros: { partido_id: FINAL_COPA } },
      }
    }
    soloLaFinal(id)
    await marcasDePrueba('tiros')
    // `consultas.tiros` sobre el Gold de ejemplo (generar_mocks.py), con su `apodo`.
    const { default: datos } = await import('./datos/tiros.json')
    return datos as unknown as Consulta<TiroDePartido[]>
  },

  async xtJugadores(id) {
    soloLaFinal(id)
    await marcasDePrueba('xt-jugadores')
    const { default: datos } = await import('./datos/xt-jugadores.json')
    return datos as unknown as Consulta<XtDeJugador[]>
  },

  async xtZonas(id) {
    soloLaFinal(id)
    await marcasDePrueba('xt-zonas')
    const { default: datos } = await import('./datos/xt-zonas.json')
    return datos as unknown as Consulta<XtZonas>
  },

  async jugador(id, jugadorId) {
    soloLaFinal(id)
    await marcasDePrueba('jugador')
    const { default: datos } = await import('./datos/jugadores.json')
    const jugadores = datos as unknown as Record<string, Consulta<JugadorEnPartido>>
    const jugador = jugadores[jugadorId]
    if (!jugador) throw new NoEncontrado(`El jugador ${jugadorId} no jugó este partido`)
    return jugador
  },

  async foto360(id, eventoId) {
    if (id !== FINAL) return null
    await marcasDePrueba('foto-360')
    const { default: datos } = await import('./datos/replay.json')
    return foto360DeEjemplo(datos as unknown as MensajeReplay[], eventoId)
  },

  // El seguimiento de ejemplo solo sale con `?seguimiento` en la dirección: así la final de
  // siempre sigue sin él (con el balón de los eventos) y las capturas prueban las dos.
  async seguimiento(id, periodo, desde, hasta) {
    if (id !== FINAL || !conSeguimiento()) return null
    await marcasDePrueba('seguimiento')
    return seguimientoDeEjemplo(periodo, desde, hasta)
  },

  async colocacion(id, periodo, desde, hasta) {
    if (id !== FINAL || !conSeguimiento()) return null
    await marcasDePrueba('colocacion')
    return colocacionDeEjemplo(seguimientoDeEjemplo(periodo, desde, hasta))
  },

  async fisico(id) {
    if (id !== FINAL || !conSeguimiento()) return null
    await marcasDePrueba('fisico')
    // De ejemplo: cifras plausibles para los onces de la final, no las reales.
    const filas = [
      ...ONCE_ESPANA.map(([dorsal, nombre], i) => ({ lado: 'local' as const, dorsal, nombre, i })),
      ...ONCE_INGLATERRA.map(([dorsal, nombre], i) => ({ lado: 'visitante' as const, dorsal, nombre, i })),
    ].map(({ lado, dorsal, nombre, i }) => ({
      lado,
      dorsal,
      nombre,
      jugador_id: null,
      portero: i === 0,
      distancia: i === 0 ? 5.1 : Math.round((9.4 + ((dorsal * 7) % 30) / 10) * 1000) / 1000,
      punta: i === 0 ? 22.3 : Math.round((27 + ((dorsal * 13) % 80) / 10) * 10) / 10,
      sprints: i === 0 ? 0 : (dorsal * 5) % 23,
    }))
    return {
      datos: filas.sort((a, b) => b.distancia - a.distancia),
      fuente: { tabla: 'gold.seguimiento, gold.seguimiento_jugador', filtros: { partido_id: FINAL } },
    }
  },

  async seguimientoDeJugador(id) {
    if (id !== FINAL || !conSeguimiento()) return null
    await marcasDePrueba('seguimiento-jugador')
    // De ejemplo: un extremo izquierdo que vive pegado a la banda y llega al área.
    const celdas: [number, number, number][] = []
    for (let c = 6; c < 23; c++)
      for (let f = 0; f < 7; f++) {
        const peso = Math.exp(-((c - 17) ** 2) / 40 - ((f - 2) ** 2) / 6)
        if (peso > 0.05) celdas.push([c, f, Math.round(peso * 400) / 100])
      }
    const datos: SeguimientoDeJugador = {
      lado: 'local',
      dorsal: 17,
      nombre: 'Nico Williams',
      calor: { fotogramas: 25000, celdas: celdas.sort((a, b) => b[2] - a[2]) },
      fisico: { distancia: 12.3, punta: 33.4, sprints: 19 },
    }
    return {
      datos,
      fuente: { tabla: 'gold.seguimiento, gold.seguimiento_jugador', filtros: { partido_id: FINAL } },
    }
  },

  async presiones(id) {
    if (id !== FINAL || !conSeguimiento()) return null
    await marcasDePrueba('presiones')
    return {
      datos: [
        { presiona: 'local', periodo: 1, desde: 412.4, hasta: 415.0, jugadores: 3, dorsales: [7, 10, 16], nombres: ['Álvaro Morata', 'Dani Olmo', 'Rodri'], recupera: true },
        { presiona: 'visitante', periodo: 1, desde: 1288.0, hasta: 1290.2, jugadores: 4, dorsales: [4, 9, 10, 26], nombres: ['Declan Rice', 'Harry Kane', 'Jude Bellingham', 'Kobbie Mainoo'], recupera: false },
        { presiona: 'local', periodo: 2, desde: 3105.6, hasta: 3107.0, jugadores: 3, dorsales: [8, 16, 19], nombres: ['Fabián Ruiz', 'Rodri', 'Lamine Yamal'], recupera: true },
      ],
      fuente: { tabla: 'gold.seguimiento, gold.seguimiento_jugador', filtros: { partido_id: FINAL } },
    }
  },

  async rivalesSuperados(id) {
    if (id !== FINAL) return null
    await marcasDePrueba('rivales-superados')
    const { default: datos } = await import('./datos/jugadores.json')
    return rivalesDeEjemplo(datos as unknown as Record<string, Consulta<JugadorEnPartido>>)
  },

  async presionAlRecibir(id) {
    if (id !== FINAL) return null
    await marcasDePrueba('presion-al-recibir')
    const { default: datos } = await import('./datos/jugadores.json')
    return presionDeEjemplo(datos as unknown as Record<string, Consulta<JugadorEnPartido>>)
  },

  replay(id, { velocidad = 30, desde = 0 }, { alEvento, alAlerta, alExplicacion, alCerrar }) {
    let parado = false
    let espera: number | undefined
    const explicando: number[] = []

    async function reproducir() {
      soloLaFinal(id)
      const guion = await respuestas(id)
      const { default: datos } = await import('./datos/replay.json')
      // Cada evento lleva el id con el que se pide su foto 360 (`foto360DeEjemplo`).
      const todos = (datos as unknown as MensajeReplay[]).map((mensaje, i) =>
        mensaje.evento === 'evento'
          ? { ...mensaje, datos: { ...mensaje.datos, evento_id: idDeEjemplo(i) } }
          : mensaje,
      ) as MensajeReplay[]
      const inicio = todos.findIndex((mensaje) => mensaje.datos.minuto >= desde)
      const mensajes = inicio < 0 ? [] : todos.slice(inicio)
      const segundo = ({ datos }: MensajeReplay) => datos.minuto * 60 + datos.segundo

      let i = 0
      // La hora a la que toca cada mensaje se cuenta desde el principio: los
      // temporizadores del navegador no bajan de unos milisegundos y, a mucha
      // velocidad, esperar evento a evento acumularía retraso.
      let toca = performance.now()
      const avanzar = () => {
        while (!parado && i < mensajes.length) {
          const mensaje = mensajes[i]!
          i += 1
          if (mensaje.evento === 'evento') alEvento(mensaje.datos)
          else {
            const alerta = mensaje.datos as Alerta
            alAlerta(alerta)
            // Como el Analista proactivo: explica solo la alerta un rato después. La
            // que el Crítico rechaza no se ofrece sola.
            if (alerta.tipo !== TIPO_RECHAZADO) {
              const fuente = { tabla: 'alerta del Observador', filtros: { tipo: alerta.tipo, minuto: alerta.minuto } }
              const { minuto, segundo, tipo, seleccion } = alerta
              explicando.push(
                window.setTimeout(
                  () =>
                    !parado &&
                    alExplicacion?.({
                      alerta: { minuto, segundo, tipo, seleccion },
                      respuesta: { ...explicacionDe(guion, alerta), fuentes: [fuente], guardada: false },
                    }),
                  ESPERA_EXPLICACION * 2,
                ),
              )
            }
          }
          // Como `ReplaySource`: entre una parte y la siguiente no se espera.
          const siguiente = mensajes[i]
          const salto = siguiente ? segundo(siguiente) - segundo(mensaje) : 0
          if (salto > 0) toca += (salto * 1000) / velocidad
          const falta = toca - performance.now()
          if (salto > 0 && falta > 0) {
            espera = window.setTimeout(avanzar, falta)
            return
          }
        }
        if (!parado) alCerrar?.(true)
      }
      if (!parado) avanzar()
    }

    reproducir().catch(() => alCerrar?.(false))
    return () => {
      parado = true
      window.clearTimeout(espera)
      explicando.forEach((espera) => window.clearTimeout(espera))
    }
  },

  async directo() {
    await marcasDePrueba('directo')
    return { datos: DIRECTOS, fuente: { tabla: 'gold.partido, gold.partido_directo', filtros: { origen: 'directo' } } }
  },

  flujoDirecto(id, { alEstado, alEstadisticas, alAlerta, alExplicacion }) {
    // Un partido a mitad (2H, 63'): lo que ya ha pasado llega de golpe y el reloj sigue.
    const esperas: number[] = []
    let minuto = DIRECTO_MINUTO
    const lectura = () => {
      alEstado({ estado: '2H', minuto })
      alEstadisticas({
        minuto,
        segundo: 0,
        periodo: 2,
        por_seleccion: {
          [DIRECTO_LOCAL]: { tiros: 9 + (minuto - DIRECTO_MINUTO), tiros_a_puerta: 4, posesion: 56, corners: 6 },
          [DIRECTO_VISITANTE]: { tiros: 5, tiros_a_puerta: 2, posesion: 44, corners: 2 },
        },
      })
    }
    esperas.push(
      window.setTimeout(() => {
        lectura()
        for (const alerta of ALERTAS_DIRECTO) alAlerta(alerta)
      }, 0),
    )
    esperas.push(
      window.setTimeout(() => {
        for (const alerta of ALERTAS_DIRECTO) {
          const { minuto: m, segundo, tipo, seleccion } = alerta
          alExplicacion({
            alerta: { minuto: m, segundo, tipo, seleccion },
            respuesta: {
              texto: EXPLICACIONES_DIRECTO[tipo] ?? '',
              fuentes: [{ tabla: 'gold.estadistica_directo', filtros: { partido_id: id } }],
              veredicto: { ok: true, cifras_sin_respaldo: [], cifras_respaldadas: [] },
              verificada: true,
              guardada: false,
            },
          })
        }
      }, ESPERA_EXPLICACION),
    )
    const reloj = window.setInterval(() => {
      minuto += 1
      lectura()
    }, 60_000)
    return () => {
      esperas.forEach((espera) => window.clearTimeout(espera))
      window.clearInterval(reloj)
    }
  },

  async explicar(id, alerta) {
    const guion = await respuestas(id)
    const { rechazada } = guion
    // El modelo real tarda: así se ve a la camiseta del Analista trabajando.
    await new Promise((resolver) => setTimeout(resolver, ESPERA_EXPLICACION))
    // Como `Analista.explicar`: la fuente es la propia alerta.
    const fuente = { tabla: 'alerta del Observador', filtros: { tipo: alerta.tipo, minuto: alerta.minuto } }
    // Un caso rechazado por el Crítico, para ver el sello rojo.
    if (alerta.tipo === TIPO_RECHAZADO) return { ...rechazada, fuentes: [fuente] }
    return { ...explicacionDe(guion, alerta), fuentes: [fuente] }
  },

  async preguntar(id, texto, alProgreso) {
    const { pregunta: generica, preguntas } = await respuestas(id)
    // La pregunta propuesta tiene su guion; cualquier otra, la respuesta genérica.
    const pregunta = preguntas[texto] ?? generica
    // Como el modelo real, tarda y cuenta lo que hace: se ve al Analista trabajando.
    const pasos: PasoAnalista[] = [
      { paso: 'herramienta', herramienta: 'metricas_tramos' },
      { paso: 'verificando' },
    ]
    for (const paso of pasos) {
      await new Promise((resolver) => setTimeout(resolver, ESPERA_EXPLICACION / 2))
      alProgreso?.(paso)
    }
    await new Promise((resolver) => setTimeout(resolver, ESPERA_EXPLICACION / 2))
    const fuente = { tabla: 'gold.metrica_tramo', filtros: { partido_id: id } }
    return { ...pregunta, fuentes: [fuente], guardada: false }
  },

  async preguntarDelTorneo(pregunta, alProgreso) {
    // Una pregunta sobre la Copa América (ADR 0016) se responde con los datos de ejemplo de ese torneo.
    const deLaCopa = /copa am[eé]rica/i.test(pregunta)
    const pasos: PasoAnalista[] = [
      { paso: 'herramienta', herramienta: 'listar_partidos' },
      { paso: 'verificando' },
    ]
    for (const paso of pasos) {
      await new Promise((resolver) => setTimeout(resolver, ESPERA_EXPLICACION / 2))
      alProgreso?.(paso)
    }
    await new Promise((resolver) => setTimeout(resolver, ESPERA_EXPLICACION / 2))
    const filtros: Record<string, string> = { fase: 'Final' }
    if (deLaCopa) filtros.origen = 'copa_america2024'
    const fuente = { tabla: 'gold.partido', filtros }
    return {
      texto: deLaCopa
        ? 'Argentina ganó la final 1-0 a Colombia. Es una respuesta de ejemplo, sin conexión con el Analista.'
        : 'España ganó la final 2-1 a Inglaterra. Es una respuesta de ejemplo, sin conexión con el Analista.',
      fuentes: [fuente],
      veredicto: { ok: true, cifras_sin_respaldo: [], cifras_respaldadas: [] },
      verificada: true,
      guardada: false,
    }
  },

  async informeSeleccion(seleccion) {
    await marcasDePrueba('seleccion')
    return DATOS_SELECCION[seleccion]?.informe ?? ''
  },

  async prepararRival(seleccion) {
    await marcasDePrueba('seleccion')
    return DATOS_SELECCION[seleccion]?.rival ?? ''
  },

  async estilo(seleccion) {
    await marcasDePrueba('seleccion')
    return DATOS_SELECCION[seleccion]?.estilo ?? null
  },

  async rankingTorneo(torneo) {
    await marcasDePrueba('torneo-ranking')
    if (torneo === 'copa_america2024') return copaAmerica.ranking
    const { default: datos } = await import('./datos/torneo.json')
    return datos.ranking as unknown as Consulta<FilaRanking[]>
  },

  async goleadoresTorneo(torneo) {
    await marcasDePrueba('torneo-goleadores')
    if (torneo === 'copa_america2024') return copaAmerica.goleadores
    const { default: datos } = await import('./datos/torneo.json')
    return datos.goleadores as unknown as Consulta<Goleador[]>
  },

  async informe(id) {
    soloLaFinal(id)
    // Para comprobar «Reintentar»: mientras exista esta marca, el informe falla.
    // La prueba (captura.mjs) la quita al ver el error; así el reintento acierta.
    if (sessionStorage.getItem(FALLA_UNA_VEZ) === 'informe') throw new Error('Fallo de prueba')
    // Para fotografiar el estado de carga: con esta marca el informe no llega nunca.
    if (sessionStorage.getItem(CARGA_LENTA) === 'informe') await new Promise<never>(() => {})
    return (await import('./datos/informe.json')).default.markdown
  },

  async informeDatos(id) {
    soloLaFinal(id)
    if (sessionStorage.getItem(FALLA_UNA_VEZ) === 'informe') throw new Error('Fallo de prueba')
    if (sessionStorage.getItem(CARGA_LENTA) === 'informe') await new Promise<never>(() => {})
    const { default: datos } = await import('./datos/informe-datos.json')
    return datos as unknown as InformeDatos
  },
}

/**
 * Un partido subido con equipos que no están en `estilos/selecciones` (T1303): dos clubes
 * inventados. Se abre por su id (no sale en la lista de subidos) y enseña las pantallas de la
 * final con España e Inglaterra cambiadas por esos nombres, también en los textos.
 */
const ID_SUBIDO_CLUBES = 2_000_000_002
const clubes = subidoClubesJson as unknown as Consulta<Partido>
const NOMBRES_CLUBES: [string, string][] = [
  ['Spain', clubes.datos.local],
  ['España', clubes.datos.local],
  ['England', clubes.datos.visitante],
  ['Inglaterra', clubes.datos.visitante],
]

function alClub<T>(valor: T): T {
  let texto = JSON.stringify(valor)
  if (texto === undefined) return valor
  for (const [antes, despues] of NOMBRES_CLUBES) texto = texto.split(antes).join(despues)
  return JSON.parse(texto) as T
}

/** Lo contrario para lo que se pide: el nombre del club vuelve a ser el de los datos. */
const deClub = (valor: unknown): unknown =>
  valor === clubes.datos.local ? 'Spain' : valor === clubes.datos.visitante ? 'England' : valor

type Llamable = (...args: unknown[]) => unknown

/**
 * Los datos de la final servidos como los de otro partido llevan su `partido_id`, también
 * en las fuentes: si no, «Fuentes de esta vista» mezclaba el id de la final con el suyo.
 */
function conPartidoId<T>(valor: T, id: number): T {
  if (Array.isArray(valor)) return valor.map((v) => conPartidoId(v, id)) as T
  if (valor && typeof valor === 'object') {
    return Object.fromEntries(
      Object.entries(valor).map(([clave, v]) => [
        clave,
        clave === 'partido_id' && v === FINAL ? id : conPartidoId(v, id),
      ]),
    ) as T
  }
  return valor
}

function conClubes(base: ClienteApi): ClienteApi {
  const envuelto: Record<string, Llamable> = {}
  for (const [nombre, metodo] of Object.entries(base) as [string, Llamable][]) {
    envuelto[nombre] = (...args) => {
      if (args[0] !== ID_SUBIDO_CLUBES) return metodo(...args)
      if (nombre === 'partido') return Promise.resolve(clubes)
      const pedido = [
        FINAL,
        ...args.slice(1).map((arg) => {
          if (arg && typeof arg === 'object') {
            // Las funciones de aviso del replay reciben los datos con los nombres de los clubes.
            return Object.fromEntries(
              Object.entries(arg).map(([clave, valor]) => [
                clave,
                typeof valor === 'function' ? (...x: unknown[]) => valor(...x.map(alClub)) : valor,
              ]),
            )
          }
          return deClub(arg)
        }),
      ]
      const resultado = metodo(...pedido)
      return resultado instanceof Promise
        ? resultado.then((r) => conPartidoId(alClub(r), ID_SUBIDO_CLUBES))
        : resultado
    }
  }
  return envuelto as unknown as ClienteApi
}

/**
 * Un partido subido de Wyscout (T1402): no trae xG, así que el resumen lo manda como `null`.
 * Se abre por su id (no sale en la lista de subidos) y enseña las pantallas de la final con
 * las métricas de `subido-wyscout.json`, que no llevan xG.
 */
const ID_SUBIDO_WYSCOUT = 2_000_000_003
const wyscout = subidoWyscoutJson as unknown as {
  partido: Consulta<Partido>
  metricas: Metricas
  /** Los tiros de la final sin xG de StatsBomb y con el propio (ADR 0017). */
  tiros: Consulta<TiroDePartido[]>
}

function conWyscout(base: ClienteApi): ClienteApi {
  const envuelto: Record<string, Llamable> = {}
  for (const [nombre, metodo] of Object.entries(base) as [string, Llamable][]) {
    envuelto[nombre] = (...args) => {
      if (args[0] !== ID_SUBIDO_WYSCOUT) return metodo(...args)
      if (nombre === 'partido') return Promise.resolve(wyscout.partido)
      if (nombre === 'metricas') return Promise.resolve(conPartidoId(wyscout.metricas, ID_SUBIDO_WYSCOUT))
      if (nombre === 'tiros') return Promise.resolve(conPartidoId(wyscout.tiros, ID_SUBIDO_WYSCOUT))
      const resultado = metodo(FINAL, ...args.slice(1))
      return resultado instanceof Promise
        ? resultado.then((r) => conPartidoId(r, ID_SUBIDO_WYSCOUT))
        : resultado
    }
  }
  return envuelto as unknown as ClienteApi
}

/**
 * Un partido que se decide en los penaltis (T2601): la fixture no trae ninguno, así que
 * `partido-tanda.json` es la final con 1–1 y una tanda de 4–5. Se abre por su id y enseña el
 * resto de pantallas de la final.
 */
const ID_CON_TANDA = 2_000_000_004
const conTandaJson = partidoTandaJson as unknown as Consulta<Partido>

function conTanda(base: ClienteApi): ClienteApi {
  const envuelto: Record<string, Llamable> = {}
  for (const [nombre, metodo] of Object.entries(base) as [string, Llamable][]) {
    envuelto[nombre] = (...args) => {
      if (args[0] !== ID_CON_TANDA) return metodo(...args)
      if (nombre === 'partido') return Promise.resolve(conTandaJson)
      const resultado = metodo(FINAL, ...args.slice(1))
      return resultado instanceof Promise
        ? resultado.then((r) => conPartidoId(r, ID_CON_TANDA))
        : resultado
    }
  }
  return envuelto as unknown as ClienteApi
}

export const clienteMock: ClienteApi = conTanda(conWyscout(conClubes(clienteBase)))
