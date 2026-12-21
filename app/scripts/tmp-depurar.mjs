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
await pagina.goto(base + '/partido/3943043', { waitUntil: 'networkidle' })
await pagina.getByRole('button', { name: 'Reproducir', exact: true }).click()
await pagina.waitForTimeout(1500)
const filas = await pagina.evaluate(
  () =>
    new Promise((resolver) => {
      const salida = []
      const inicio = performance.now()
      requestAnimationFrame(function m(ahora) {
        salida.push([
          Math.round(ahora - inicio),
          document.querySelector('[data-balon]')?.getAttribute('transform'),
          document.querySelector('[role=progressbar]')?.getAttribute('aria-valuetext'),
        ])
        if (ahora - inicio < 400) requestAnimationFrame(m)
        else resolver(salida)
      })
    }),
)
console.log(filas.map((f) => f.join(' | ')).join('\n'))
await navegador.close()
await servidor.close()
