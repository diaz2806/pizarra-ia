import { chromium } from '@playwright/test'
import { createServer } from 'vite'

process.env.VITE_API_URL = ''
const servidor = await createServer({ root: process.cwd(), server: { port: 5188 } })
await servidor.listen()
const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
const navegador = await chromium.launch()
const pagina = await navegador.newPage({ viewport: { width: 1440, height: 900 } })
await pagina.goto(base + '/mi-partido', { waitUntil: 'networkidle' })
await pagina.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0) })
for (let i = 0; i < 25; i += 1) {
  await pagina.keyboard.press('Tab')
  console.log(
    await pagina.evaluate(() => {
      const el = document.activeElement
      const e = getComputedStyle(el)
      return `${el.tagName} type=${el.type ?? ''} label=${el.labels?.[0]?.textContent ?? ''} outline=${e.outlineStyle} ${e.outlineColor} fv=${el.matches(':focus-visible')}`
    }),
  )
}
await navegador.close()
await servidor.close()
