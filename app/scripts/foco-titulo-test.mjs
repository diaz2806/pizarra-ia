// T2501 · Al navegar, el foco pasa al h1 de la página nueva y el título cambia.
// Levanta Vite con los datos de ejemplo y recorre la app con Chromium (Playwright).
// Se lanza con `npm --prefix app run test`.
import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'
import { createServer } from 'vite'

const raiz = fileURLToPath(new URL('..', import.meta.url))
let servidor
let navegador
let base

before(async () => {
  process.env.VITE_API_URL = ''
  servidor = await createServer({ root: raiz, logLevel: 'error', server: { port: 5199, strictPort: false } })
  await servidor.listen()
  base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
  navegador = await chromium.launch()
})

after(async () => {
  await navegador?.close()
  await servidor?.close()
})

const focoEnH1 = () => document.activeElement?.tagName === 'H1'

test('de Inicio a la final con Enter: el foco está en el h1 y el título cambió', async () => {
  const pagina = await navegador.newPage({ viewport: { width: 1280, height: 900 } })
  await pagina.goto(base + '/', { waitUntil: 'networkidle' })
  assert.equal(await pagina.title(), 'Inicio · TacticFox')

  const enlace = pagina.getByRole('link', { name: 'Ver la final' })
  await enlace.waitFor({ timeout: 8000 })
  await enlace.focus()
  await pagina.keyboard.press('Enter')

  // Los datos llegan después del h1 de «cargando»: el título completo y el foco, ya en el h1 final.
  await pagina.waitForFunction(() => document.title.startsWith('Final · '), null, { timeout: 8000 })
  await pagina.waitForFunction(focoEnH1, null, { timeout: 8000 })
  const titulo = await pagina.title()
  assert.match(titulo, /^Final · .+ \d+–\d+ .+ · TacticFox$/)
  assert.equal(await pagina.evaluate(() => document.activeElement?.tagName), 'H1')
  assert.equal(await pagina.evaluate(() => getComputedStyle(document.activeElement).outlineStyle), 'none')
  await pagina.close()
})

test('en otras páginas el título lleva el nombre de la página', async () => {
  const pagina = await navegador.newPage({ viewport: { width: 1280, height: 900 } })
  await pagina.goto(base + '/torneo', { waitUntil: 'networkidle' })
  assert.equal(await pagina.title(), 'Torneo · TacticFox')
  await pagina.close()
})
