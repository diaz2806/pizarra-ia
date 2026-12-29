// Modo estático (demo de GitHub Pages): genera una exportación de la final con T701 sobre el
// fixture, la sirve en /demo y recorre la app con `VITE_MODO=estatico`.
// Lo usan `demo-test.mjs` (solo comprueba) y `captura.mjs` (además, capturas).
import { spawnSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { extname, join, normalize, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

import { createServer } from 'vite'

const raiz = fileURLToPath(new URL('..', import.meta.url))
const raizRepo = fileURLToPath(new URL('../..', import.meta.url))
const FINAL = 3943043
const TIPOS = { '.json': 'application/json', '.md': 'text/markdown; charset=utf-8' }

// Lo que escribe `tests/exportar_demo_prueba.py`.
const CON_RESPUESTA = '¿Cómo presionó cada selección?'
const SIN_RESPUESTA = '¿Qué cambió después del descanso?'
const TEXTO_RESPUESTA = 'Respuesta guardada de prueba, verificada contra Gold.'
const AVISO =
  'En la demo solo están las preguntas propuestas; con el proyecto en local puedes preguntar lo que quieras'

/** Exporta la final con el exportador de T701 (Python) a una carpeta temporal. */
export function exportarPrueba() {
  const carpeta = mkdtempSync(join(tmpdir(), 'pizarra-demo-'))
  const python = process.env.PYTHON ?? 'python'
  const resultado = spawnSync(python, ['-m', 'tests.exportar_demo_prueba', carpeta], {
    cwd: raizRepo,
    encoding: 'utf-8',
  })
  if (resultado.status !== 0) {
    rmSync(carpeta, { recursive: true, force: true })
    throw new Error(`No se ha podido exportar la final:\n${resultado.stderr || resultado.error}`)
  }
  return carpeta
}

/** Sirve `carpeta` en `/demo`. Lo que no existe da 404, como GitHub Pages. */
function servirCarpeta(carpeta) {
  return {
    name: 'servir-demo',
    configureServer(servidor) {
      servidor.middlewares.use('/demo', (peticion, respuesta) => {
        const ruta = normalize(join(carpeta, decodeURIComponent(peticion.url.split('?')[0])))
        const dentro = ruta.startsWith(carpeta + sep)
        if (!dentro || !existsSync(ruta) || !statSync(ruta).isFile()) {
          respuesta.statusCode = 404
          respuesta.end()
          return
        }
        respuesta.setHeader('Content-Type', TIPOS[extname(ruta)] ?? 'application/octet-stream')
        respuesta.end(readFileSync(ruta))
      })
    },
  }
}

/** Arranca la app en modo estático sobre `carpeta`; devuelve `{ servidor, base }`. */
export async function servirDemo(carpeta) {
  const anterior = { ...process.env }
  Object.assign(process.env, { VITE_MODO: 'estatico', VITE_DATOS_URL: '/demo', VITE_API_URL: '' })
  try {
    const servidor = await createServer({
      root: raiz,
      plugins: [servirCarpeta(carpeta)],
      server: { port: 5198, strictPort: false },
    })
    await servidor.listen()
    return { servidor, base: servidor.resolvedUrls.local[0].replace(/\/$/, '') }
  } finally {
    // Vite ya ha leído el entorno: se devuelve como estaba para no afectar a otras variantes.
    for (const clave of ['VITE_MODO', 'VITE_DATOS_URL', 'VITE_API_URL']) {
      if (anterior[clave] === undefined) delete process.env[clave]
      else process.env[clave] = anterior[clave]
    }
  }
}

/**
 * T2003: espera a que acaben las entradas de tarjetas y el recuento de las cifras, para que la
 * captura salga con los valores finales. No toca el resto de animaciones (bucles, el gol pausado).
 */
export async function esperarAnimaciones(pagina) {
  await pagina.waitForFunction(
    () =>
      !document.querySelector('[data-contando]') &&
      document
        .getAnimations()
        .every((a) => a.animationName !== 'entra-tarjeta' || a.playState === 'finished'),
    null,
    { timeout: 5000 },
  )
}

const esperar = (condicion, mensaje) => {
  if (!condicion) throw new Error(mensaje)
}

/**
 * Inicio → Partido (replay con alertas y explicación) → Pregunta → Jugador.
 * `capturar(nombre)` guarda una captura (o no hace nada).
 */
export async function recorrer(pagina, base, capturar = async () => {}) {
  const errores = []
  const peticiones404 = []
  pagina.on('pageerror', (error) => errores.push(error.message))
  pagina.on('console', (m) => m.type() === 'error' && errores.push(m.text()))
  pagina.on('response', (r) => {
    if (r.status() === 404 && r.url().includes('/demo/')) peticiones404.push(r.url())
  })
  const boton = (name) => pagina.getByRole('button', { name, exact: true })
  const pestana = async (nombre) => {
    const t = pagina.getByRole('tablist', { name: 'Secciones' }).getByRole('tab', { name: nombre })
    if (await t.isVisible()) await t.click()
  }
  const tomar = async (nombre) => {
    await pagina.evaluate(() => document.fonts.ready)
    await esperarAnimaciones(pagina)
    await capturar(nombre)
  }

  // Inicio: la lista de partidos sale de api/partidos.json, con la franja de demo.
  await pagina.goto(`${base}/`, { waitUntil: 'networkidle' })
  await pagina.getByText('Demo con datos precalculados de la Euro 2024 y la Copa América 2024').waitFor()
  const enlace = pagina.locator(`a[href="#/partido/${FINAL}"]`).first()
  await enlace.waitFor({ timeout: 10_000 })
  await tomar('inicio')

  // Partido: se llega con el enrutador de hash.
  await enlace.click()
  await pagina.waitForURL(new RegExp(`/#/partido/${FINAL}$`))
  await pagina.locator('h1', { hasText: 'Inglaterra' }).first().waitFor({ timeout: 10_000 })
  await tomar('partido')

  // Replay: eventos y alertas de replay.json, hasta el marcador final.
  await boton('Reproducir').click()
  await boton('Pausar').click()
  await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })
  for (let i = 0; i < 130; i += 1) {
    if ((await pagina.locator('h1').first().textContent()) === 'España 2, Inglaterra 1') break
    await pagina.keyboard.press('ArrowRight')
  }
  const final = await pagina.locator('h1').first().textContent()
  esperar(final === 'España 2, Inglaterra 1', `El replay acaba en «${final}»`)
  await pestana('Vestuario')
  const alertas = pagina.locator('ol[aria-live="polite"] li')
  esperar((await alertas.count()) > 0, 'El vestuario no tiene alertas')
  // La explicación guardada del gol llega detrás de su alerta.
  const explicada = alertas.filter({ hasText: 'lo ha explicado sin que se lo pidas' })
  await explicada.first().getByText('Revisado: verificado').waitFor({ timeout: 10_000 })
  esperar((await explicada.count()) === 1, 'Solo el gol tiene explicación guardada')
  await tomar('replay')

  // Pregunta: solo se proponen las que tienen respuesta guardada.
  await pestana('Pregunta')
  const propuestas = pagina.getByRole('list', { name: 'Preguntas propuestas' })
  await propuestas.getByRole('button', { name: CON_RESPUESTA }).waitFor()
  esperar(
    (await propuestas.getByRole('button', { name: SIN_RESPUESTA }).count()) === 0,
    'La demo propone una pregunta sin respuesta guardada',
  )
  await propuestas.getByRole('button', { name: CON_RESPUESTA }).click()
  const chat = pagina.getByLabel('Conversación')
  await chat.getByText(TEXTO_RESPUESTA).waitFor()
  await chat.getByText('Revisado: verificado').waitFor()
  // Una pregunta libre que no está guardada: aviso claro, no un fallo.
  await pagina.getByLabel(/^Tu pregunta sobre/).fill('¿Cuántos córners hubo?')
  await pagina.getByRole('button', { name: 'Preguntar', exact: true }).click()
  await chat.getByText(AVISO).waitFor()
  await tomar('pregunta')

  // Jugador: la ficha sale de jugadores/<id>.json (el enlace va desde la red de pases).
  await pestana('Directo')
  await boton('Red de pases').click()
  // Con el replay ya empezado, la red es la del tramo en curso.
  const enlaces = pagina.getByRole('list', { name: /^Jugadores de / }).getByRole('link')
  await enlaces.first().waitFor({ timeout: 10_000 })
  esperar((await enlaces.count()) >= 8, 'La red de pases no enlaza a sus jugadores')
  const ficha = (await enlaces.first().getAttribute('href')) ?? ''
  esperar(/^#\/partido\/3943043\/jugador\/\d+$/.test(ficha), `Enlace de jugador: «${ficha}»`)
  await enlaces.first().click()
  await pagina.getByRole('img', { name: /^Mapa de acciones de / }).waitFor({ timeout: 10_000 })
  esperar((await pagina.getByLabel(/^Fuente: /).count()) > 0, 'La ficha del jugador no trae su fuente')
  await tomar('jugador')

  esperar(errores.length === 0, `Errores en la consola:\n${errores.join('\n')}`)
  // Lo único que puede faltar son los informes que la exportación no trae.
  const faltan = peticiones404.filter((url) => !/\/(informe|rival|estilo|informe\/datos)\.(md|json)$/.test(url))
  esperar(faltan.length === 0, `La demo pide ficheros que no existen:\n${faltan.join('\n')}`)
}
