/** La API de mentira, con los datos que genera `scripts/generar_mocks.py`. */
import type {
  Alerta,
  ClienteApi,
  ComprobacionPartido,
  Consulta,
  EstiloJuego,
  EventoReplay,
  FilaRanking,
  Goleador,
  InformeDatos,
  JugadorEnPartido,
  Metricas,
  Partido,
  RedPases,
  PasoAnalista,
  Respuesta,
  TiroDePartido,
  XtDeJugador,
  XtZonas,
} from '../api/tipos'
import { NoEncontrado, SinConexion } from '../api/errores'
import comprobarJson from './datos/comprobar.json'
import partidoTandaJson from './datos/partido-tanda.json'
import partidosJson from './datos/partidos.json'
import seleccionesJson from './datos/selecciones.json'
import subidoClubesJson from './datos/subido-clubes.json'
import subidosJson from './datos/subidos.json'
import subidoWyscoutJson from './datos/subido-wyscout.json'

const FINAL = 3943043
const partidos = partidosJson as unknown as Consulta<Partido[]>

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
  if (id !== FINAL && id !== ID_SUBIDO) throw new NoEncontrado('Los datos de ejemplo solo incluyen la final')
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

  async partidos() {
    await marcasDePrueba('partidos')
    return partidos
  },

  async partido(id) {
    await marcasDePrueba('partido')
    const datos = [...partidos.datos, ...subidos.datos].find((partido) => partido.id === id)
    if (!datos) throw new NoEncontrado(`No existe el partido ${id}`)
    return { datos, fuente: { ...partidos.fuente, filtros: { id } } }
  },

  async metricas(id) {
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

  replay(id, { velocidad = 30, desde = 0 }, { alEvento, alAlerta, alExplicacion, alCerrar }) {
    let parado = false
    let espera: number | undefined
    const explicando: number[] = []

    async function reproducir() {
      soloLaFinal(id)
      const guion = await respuestas(id)
      const { default: datos } = await import('./datos/replay.json')
      const todos = datos as unknown as MensajeReplay[]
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

  async preguntarDelTorneo(_pregunta, alProgreso) {
    const pasos: PasoAnalista[] = [
      { paso: 'herramienta', herramienta: 'listar_partidos' },
      { paso: 'verificando' },
    ]
    for (const paso of pasos) {
      await new Promise((resolver) => setTimeout(resolver, ESPERA_EXPLICACION / 2))
      alProgreso?.(paso)
    }
    await new Promise((resolver) => setTimeout(resolver, ESPERA_EXPLICACION / 2))
    const fuente = { tabla: 'gold.partido', filtros: { fase: 'Final' } }
    return {
      texto:
        'España ganó la final 2-1 a Inglaterra. Es una respuesta de ejemplo, sin conexión con el Analista.',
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

  async rankingTorneo() {
    await marcasDePrueba('torneo-ranking')
    const { default: datos } = await import('./datos/torneo.json')
    return datos.ranking as unknown as Consulta<FilaRanking[]>
  },

  async goleadoresTorneo() {
    await marcasDePrueba('torneo-goleadores')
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
}

function conWyscout(base: ClienteApi): ClienteApi {
  const envuelto: Record<string, Llamable> = {}
  for (const [nombre, metodo] of Object.entries(base) as [string, Llamable][]) {
    envuelto[nombre] = (...args) => {
      if (args[0] !== ID_SUBIDO_WYSCOUT) return metodo(...args)
      if (nombre === 'partido') return Promise.resolve(wyscout.partido)
      if (nombre === 'metricas') return Promise.resolve(conPartidoId(wyscout.metricas, ID_SUBIDO_WYSCOUT))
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
