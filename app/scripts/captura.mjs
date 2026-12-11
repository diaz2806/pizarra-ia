// Guarda en app/capturas/ un PNG de cada ruta en escritorio, tableta y móvil, con los
// datos de ejemplo. Falla si alguna pantalla tiene scroll horizontal o errores.
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'
import { createServer } from 'vite'

const RUTAS = {
  inicio: '/',
  partido: '/partido/3943043',
  informe: '/partido/3943043/informe',
  camisetas: '/camisetas',
}
const PANTALLAS = {
  escritorio: { width: 1440, height: 900 },
  tableta: { width: 1024, height: 768 },
  movil: { width: 390, height: 844 },
}

// Recorre el replay de la final: un momento con pases, el instante del primer gol y,
// al terminar, las capas Tiros y Red de pases.
async function replay(pagina, capturar) {
  const boton = (name) => pagina.getByRole('button', { name, exact: true })
  const marcador = () => pagina.locator('h1').first().textContent()
  const minuto = async (tecla, veces = 1) => {
    for (let i = 0; i < veces; i += 1) await pagina.keyboard.press(tecla)
  }

  await boton('Reproducir').click()
  await boton('Pausar').click()
  await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })

  await minuto('ArrowRight', 14)
  await capturar('pases')

  for (let i = 0; i < 60 && !(await marcador()).includes('España 1'); i += 1) {
    await minuto('ArrowRight')
  }
  await minuto('ArrowLeft')
  await boton('Reproducir').click()
  await pagina.waitForFunction(() => document.querySelector('h1').textContent.includes('España 1'))
  await boton('Pausar').click()
  await capturar('gol')

  await minuto('ArrowRight', 60)
  const final = await marcador()
  if (final !== 'España 2, Inglaterra 1') throw new Error(`El replay acaba en «${final}»`)
  await boton('Tiros').click()
  await capturar('tiros')
  await boton('Red de pases').click()
  await pagina.locator('svg text', { hasText: /^16$/ }).waitFor()
  await capturar('red')

  await vestuario(pagina, capturar)
}

// El vestuario con la final ya jugada: se explica la última alerta, se ve a la camiseta
// del Analista trabajando y después el sello del Crítico con sus fuentes; luego una
// alerta que el Crítico rechaza (el mock rechaza los cambios de sistema).
async function vestuario(pagina, capturar) {
  // En móvil el vestuario es una pestaña.
  const pestana = pagina.getByRole('navigation', { name: 'Secciones' }).getByRole('button', { name: 'Vestuario' })
  if (await pestana.isVisible()) await pestana.click()

  const feed = pagina.locator('ol[aria-live="polite"]')
  const alertas = feed.locator('li')
  if ((await alertas.count()) < 10) throw new Error('El vestuario no tiene las alertas de la final')
  if ((await feed.locator('li[class*="activa"]').count()) !== 1) {
    throw new Error('Debe haber una sola alerta activa')
  }
  const porque = (alerta) => alerta.getByRole('button', { name: /^¿Por qué\?/ })

  // El gol de España en el 86'.
  const ultima = alertas.filter({ hasText: 'Gol de España: ' }).first()
  await porque(ultima).click()
  await pagina.getByRole('img', { name: 'Analista, trabajando' }).waitFor()
  // Mientras trabaja, las demás no se pueden pedir.
  const otra = alertas.filter({ hasText: 'Gol de Inglaterra' })
  if ((await porque(otra).getAttribute('aria-disabled')) !== 'true') {
    throw new Error('Se puede pedir otra explicación mientras el Analista trabaja')
  }
  await capturar('vestuario-trabajando')
  await ultima.getByText('Revisado: verificado').waitFor()
  if ((await ultima.locator('details').count()) < 1) throw new Error('Faltan los chips de fuente')

  const cambio = alertas.filter({ hasText: 'cambia de sistema' }).first()
  await porque(cambio).click()
  await cambio.getByText('Revisado: sin verificar').waitFor()
  await cambio.scrollIntoViewIfNeeded()
  await capturar('vestuario-sello')

  await momentum(pagina, capturar, pestana)
  await caraACara(pagina, capturar)
  await pregunta(pagina, capturar)
}

const abrirPestana = async (pagina, nombre) => {
  const pestana = pagina.getByRole('navigation', { name: 'Secciones' }).getByRole('button', { name: nombre })
  if (await pestana.isVisible()) await pestana.click()
}

// El momentum pinta los 6 tramos y, al pulsar una marca de alerta, el replay salta a ese minuto.
async function momentum(pagina, capturar) {
  await abrirPestana(pagina, 'Directo')
  const grafico = pagina.getByRole('group', { name: 'Dominio territorial por tramo' })
  const tramos = grafico.locator('text', { hasText: /^\d+-\d+\+?'$/ })
  if ((await tramos.count()) !== 6) throw new Error('El momentum no pinta los 6 tramos')
  const marcas = grafico.getByRole('button', { name: /^Ir a la alerta/ })
  if ((await marcas.count()) < 10) throw new Error('El momentum no tiene las marcas de alerta')

  const reloj = () => pagina.locator('[role=progressbar]').getAttribute('aria-valuetext')
  const antes = await reloj()
  await marcas.first().click()
  await pagina.waitForFunction(
    (previo) => document.querySelector('[role=progressbar]').getAttribute('aria-valuetext') !== previo,
    antes,
  )
  await grafico.scrollIntoViewIfNeeded()
  await capturar('momentum', true)
}

// El cara a cara con las cinco filas.
async function caraACara(pagina, capturar) {
  await abrirPestana(pagina, 'Datos')
  const filas = pagina.locator('section', { has: pagina.getByRole('heading', { name: /^Cara a cara/ }) }).getByRole('img')
  if ((await filas.count()) !== 5) throw new Error('El cara a cara no tiene sus cinco filas')
  await capturar('cara-a-cara', true)
}

// El chat: una propuesta, la camiseta del Analista trabajando y la respuesta con sello y fuentes.
async function pregunta(pagina, capturar) {
  await abrirPestana(pagina, 'Pregunta')
  await pagina.getByRole('button', { name: '¿Cómo presionó cada selección?' }).click()
  await pagina.getByRole('img', { name: 'Analista, trabajando' }).waitFor()
  await pagina.getByText('Revisado: verificado').last().waitFor()
  const chat = pagina.getByLabel('Conversación')
  if ((await chat.locator('details').count()) < 1) throw new Error('La respuesta no trae sus fuentes')
  await capturar('pregunta', true)
}

// Con `npm run captura -- --entero` (unos 4 minutos más) la final se reproduce además
// entera a ×30, en tiempo real, mirando cada fotograma: sin parones ni saltos de reloj.
async function entero(pagina) {
  await pagina.getByRole('button', { name: 'Reproducir', exact: true }).click()
  const medida = await pagina.evaluate(
    () =>
      new Promise((resolver) => {
        const inicio = performance.now()
        let anterior = inicio
        let antes = ''
        const m = { segundos: 0, mayorParon: 0, mayorEspera: 0, saltos: [], marcador: '' }
        let cambio = inicio
        const minutos = (texto) => texto.split('+').reduce((suma, n) => suma + parseInt(n, 10), 0)
        requestAnimationFrame(function mirar(ahora) {
          m.mayorParon = Math.max(m.mayorParon, ahora - anterior)
          anterior = ahora
          const reloj = document.querySelector('[role=progressbar]').getAttribute('aria-valuetext')
          if (reloj !== antes && reloj !== 'Sin empezar') {
            // Solo se puede volver atrás del añadido de la primera parte al 46'.
            const paso = antes ? minutos(reloj) - minutos(antes) : 0
            if (paso > 1 || (paso < 0 && !antes.startsWith('45+'))) m.saltos.push([antes, reloj])
            if (antes) m.mayorEspera = Math.max(m.mayorEspera, ahora - cambio)
            antes = reloj
            cambio = ahora
          }
          if (document.querySelector('button[aria-label=Repetir]')) {
            m.segundos = (ahora - inicio) / 1000
            m.marcador = document.querySelector('h1').textContent
            resolver(m)
          } else requestAnimationFrame(mirar)
        })
      }),
  )
  console.log('Reproducción entera:', JSON.stringify(medida))
  if (medida.saltos.length || medida.marcador !== 'España 2, Inglaterra 1') {
    throw new Error('La reproducción entera tiene saltos o no acaba 2-1')
  }
}

const raiz = fileURLToPath(new URL('..', import.meta.url))
const destino = fileURLToPath(new URL('../capturas/', import.meta.url))

// Las capturas no dependen de la API aunque el entorno la tenga configurada.
process.env.VITE_API_URL = ''
const servidor = await createServer({ root: raiz, server: { port: 5199, strictPort: false } })
await servidor.listen()
const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
const fallos = []
let navegador

try {
  await mkdir(destino, { recursive: true })
  navegador = await chromium.launch()
  for (const [pantalla, viewport] of Object.entries(PANTALLAS)) {
    const pagina = await navegador.newPage({ viewport })
    const consola = [] // errores de la ruta actual
    const anotar = (texto) => {
      consola.push(texto)
      fallos.push(`${pantalla}: ${texto}`)
    }
    pagina.on('pageerror', (error) => anotar(error.message))
    pagina.on('console', (mensaje) => {
      if (mensaje.type() === 'error') anotar(mensaje.text())
    })
    for (const [nombre, ruta] of Object.entries(RUTAS)) {
      consola.length = 0
      await pagina.goto(base + ruta, { waitUntil: 'networkidle' })
      try {
        await pagina.locator('h1').first().waitFor({ state: 'attached' })
      } catch (error) {
        console.error(`No aparece el h1 en ${ruta} (${pantalla}). Errores de consola:`)
        console.error(consola.join('\n') || '(ninguno)')
        throw error
      }
      await pagina.evaluate(() => document.fonts.ready)
      // La primera es lo que se ve al entrar; la segunda, la página entera.
      await pagina.screenshot({ path: `${destino}${nombre}-${pantalla}.png` })
      await pagina.screenshot({ path: `${destino}${nombre}-${pantalla}-completa.png`, fullPage: true })
      const medir = async (vista) => {
        const sobra = await pagina.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        )
        if (sobra > 0) fallos.push(`${vista} ${pantalla}: ${sobra}px de scroll horizontal`)
      }
      await medir(nombre)
      if (nombre === 'partido') {
        await replay(pagina, async (momento, entera = false) => {
          if (!entera) await pagina.evaluate(() => window.scrollTo(0, 0))
          await pagina.waitForTimeout(400) // que terminen de trazarse las flechas
          await pagina.screenshot({ path: `${destino}${nombre}-${momento}-${pantalla}.png`, fullPage: entera })
          await medir(`${nombre}-${momento}`)
        })
      }
    }
    if (pantalla === 'escritorio' && process.argv.includes('--entero')) {
      await pagina.goto(base + RUTAS.partido, { waitUntil: 'networkidle' })
      await entero(pagina)
    }
    await pagina.close()
  }
} finally {
  await navegador?.close()
  await servidor.close()
}

if (fallos.length) {
  console.error(fallos.join('\n'))
  process.exit(1)
}
console.log(`Capturas en ${destino}`)
