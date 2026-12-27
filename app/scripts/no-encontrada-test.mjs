// T2303 · Una ruta desconocida, un partido o jugador que no existe y la API caída.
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
  servidor = await createServer({ root: raiz, logLevel: 'error', server: { port: 5198, strictPort: false } })
  await servidor.listen()
  base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
  navegador = await chromium.launch()
})

after(async () => {
  await navegador?.close()
  await servidor?.close()
})

async function abrir(ruta, marca) {
  const pagina = await navegador.newPage({ viewport: { width: 390, height: 844 } })
  if (marca) await pagina.addInitScript(([c, v]) => sessionStorage.setItem(c, v), marca)
  await pagina.goto(base + ruta, { waitUntil: 'networkidle' })
  return pagina
}

async function compruebaNoEncontrada(pagina) {
  const titulo = pagina.getByRole('heading', { level: 1, name: 'No encontramos esta jugada' })
  await titulo.waitFor({ timeout: 8000 })
  const salidas = pagina.getByRole('navigation', { name: 'Adónde ir' })
  assert.equal(await salidas.getByRole('link', { name: 'Inicio' }).getAttribute('href'), '/')
  assert.equal(await salidas.getByRole('link', { name: 'Torneo' }).getAttribute('href'), '/torneo')
}

test('una ruta desconocida enseña «No encontramos esta jugada» y no redirige', async () => {
  const pagina = await abrir('/esto/no/existe')
  await compruebaNoEncontrada(pagina)
  assert.equal(new URL(pagina.url()).pathname, '/esto/no/existe')
  await pagina.close()
})

test('un partido con un id que no existe enseña la misma página', async () => {
  const pagina = await abrir('/partido/999')
  await compruebaNoEncontrada(pagina)
  await pagina.close()
})

test('un jugador que no existe enseña la misma página', async () => {
  const pagina = await abrir('/partido/3943043/jugador/1')
  await compruebaNoEncontrada(pagina)
  await pagina.close()
})

test('si la API no responde hay un aviso con «Reintentar» que recupera la página', async () => {
  const pagina = await abrir('/partido/3943043', ['pizarra:sin-conexion', 'partido'])
  const aviso = pagina.getByRole('alert')
  await aviso.getByText('No hay conexión con la API.').waitFor({ timeout: 8000 })
  assert.equal(await pagina.getByText('No encontramos esta jugada').count(), 0)
  // T2705: panel como «No encontrada», con h1 visible, botón principal y sin el pie de ejemplo.
  await pagina.getByRole('heading', { level: 1, name: 'Sin conexión con la API' }).waitFor()
  assert.equal(await pagina.locator('.boton-principal', { hasText: 'Reintentar' }).count(), 1)
  assert.equal(await pagina.getByText('Estás viendo datos de ejemplo').isHidden(), true)
  await pagina.evaluate(() => sessionStorage.removeItem('pizarra:sin-conexion'))
  await aviso.getByRole('button', { name: 'Reintentar' }).click()
  await aviso.waitFor({ state: 'detached', timeout: 8000 })
  await pagina.close()
})
