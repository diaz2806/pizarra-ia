import { chromium } from '@playwright/test'
import { createServer } from 'vite'
import { fileURLToPath } from 'node:url'

process.env.VITE_API_URL = ''
const raiz = fileURLToPath(new URL('..', import.meta.url))
const servidor = await createServer({ root: raiz, server: { port: 5198, strictPort: false } })
await servidor.listen()
const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
const navegador = await chromium.launch()
const pagina = await navegador.newPage({ viewport: { width: 1440, height: 900 } })
const avisos = []
pagina.on('console', (m) => {
  if (m.type() === 'error' || m.type() === 'warning') avisos.push(`${new Date().toISOString().slice(17, 23)} ${m.text().slice(0, 140)}`)
})
const marca = (texto) => avisos.push(`--- ${texto}`)
await pagina.goto(base + '/partido/3943043', { waitUntil: 'networkidle' })
marca('cargada')
await pagina.getByRole('button', { name: 'Reproducir', exact: true }).click()
marca('reproduciendo')
await pagina.waitForTimeout(4000)
marca('4 s')
await pagina.getByRole('button', { name: 'Pausar', exact: true }).click()
marca('pausado')
await pagina.waitForTimeout(500)
await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })
marca('descargado')
for (let i = 0; i < 60; i += 1) {
  await pagina.keyboard.press('ArrowRight')
  if ((await pagina.locator('h1').first().textContent()).includes('España 1')) break
}
marca('saltado hasta el gol')
await pagina.waitForTimeout(500)
await pagina.keyboard.press('ArrowLeft')
await pagina.getByRole('button', { name: 'Reproducir', exact: true }).click()
await pagina.locator('[data-gol-activo]').waitFor({ state: 'attached', timeout: 30_000 })
marca('gol activo')
await pagina.waitForTimeout(2000)
marca('fin')
for (let i = 0; i < 60; i += 1) await pagina.keyboard.press('ArrowRight')
marca('final del partido')
await pagina.waitForTimeout(500)
await pagina.getByRole('button', { name: 'Tiros', exact: true }).click()
await pagina.getByRole('button', { name: 'Red de pases', exact: true }).click()
marca('capas')
await pagina.waitForTimeout(1500)
const marcas = pagina.getByRole('button', { name: /^Ir a la alerta/ })
await marcas.first().click()
marca('alerta')
await pagina.waitForTimeout(1500)
console.log(avisos.join('\n'))
await navegador.close()
await servidor.close()
