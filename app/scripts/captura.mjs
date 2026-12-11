// Guarda en app/capturas/ un PNG de cada ruta en escritorio, tableta y móvil, con los
// datos de ejemplo. Falla si alguna pantalla tiene scroll horizontal o errores.
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'
import { createServer } from 'vite'

const RUTAS = { inicio: '/', partido: '/partido/3943043', camisetas: '/camisetas' }
const PANTALLAS = {
  escritorio: { width: 1440, height: 900 },
  tableta: { width: 1024, height: 768 },
  movil: { width: 390, height: 844 },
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
    pagina.on('pageerror', (error) => fallos.push(`${pantalla}: ${error.message}`))
    pagina.on('console', (mensaje) => {
      if (mensaje.type() === 'error') fallos.push(`${pantalla}: ${mensaje.text()}`)
    })
    for (const [nombre, ruta] of Object.entries(RUTAS)) {
      await pagina.goto(base + ruta, { waitUntil: 'networkidle' })
      await pagina.locator('h1').first().waitFor({ state: 'attached' })
      await pagina.evaluate(() => document.fonts.ready)
      // La primera es lo que se ve al entrar; la segunda, la página entera.
      await pagina.screenshot({ path: `${destino}${nombre}-${pantalla}.png` })
      await pagina.screenshot({ path: `${destino}${nombre}-${pantalla}-completa.png`, fullPage: true })
      const sobra = await pagina.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      )
      if (sobra > 0) fallos.push(`${nombre} ${pantalla}: ${sobra}px de scroll horizontal`)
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
