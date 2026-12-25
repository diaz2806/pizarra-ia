// T2402 · Saca el PDF del informe de la final con Playwright (`page.pdf`) para revisarlo página a
// página, sin API (datos de ejemplo, como `captura.mjs`). Guarda en app/capturas/:
//   - informe-pdf.pdf: el mismo A4 vertical con márgenes de 15 mm que da «Descargar PDF».
//   - informe-pdf.png: captura de la primera página en medios de impresión.
// Falla si en papel salen controles, cabecera o chips ⓘ, si falta el pie con la fuente y la
// fecha, o si el informe pasa de dos hojas.
import { mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'
import { createServer } from 'vite'

const raiz = fileURLToPath(new URL('..', import.meta.url))
const destino = fileURLToPath(new URL('../capturas/', import.meta.url))
const RUTA = '/partido/3943043/informe'
// El informe de la final cabe en 2 hojas con 15 mm de margen; más sería señal de cortes o de huecos.
const MAX_HOJAS = 2

process.env.VITE_API_URL = ''
const servidor = await createServer({ root: raiz, server: { port: 5197, strictPort: false } })
await servidor.listen()
const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
const fallos = []
let navegador

try {
  await mkdir(destino, { recursive: true })
  navegador = await chromium.launch()
  // El área útil de una hoja A4 con 15 mm de margen por lado: 180 × 267 mm = 680 × 1009 px a 96 ppp.
  const pagina = await navegador.newPage({ viewport: { width: 680, height: 1009 } })
  pagina.on('pageerror', (error) => fallos.push(error.message))
  await pagina.goto(base + RUTA, { waitUntil: 'networkidle' })
  await pagina.getByRole('heading', { name: 'Momentos clave' }).waitFor({ timeout: 10_000 })
  await pagina.evaluate(() => document.fonts.ready)
  if ((await pagina.getByRole('button', { name: 'Descargar PDF' }).count()) !== 1) {
    fallos.push('Falta el botón «Descargar PDF»')
  }
  await pagina.emulateMedia({ media: 'print' })

  // Nada de pantalla en papel: botones, cabecera de la app, chat, chips ⓘ y enlaces al replay.
  const visibles = await pagina.evaluate(() => {
    const visible = (el) => {
      const r = el.getBoundingClientRect()
      return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'
    }
    const sobran = []
    for (const [nombre, selector] of [
      ['botones', 'button'],
      ['cabecera de la app', 'body header[class*="cabecera"]:not(main header)'],
      ['chips de fuente', 'details'],
      ['enlaces al replay', 'a[href*="minuto="]'],
      ['chat', '[aria-label="Conversación"]'],
      ['franja de demo', '[role="note"]'],
    ]) {
      if ([...document.querySelectorAll(selector)].some(visible)) sobran.push(nombre)
    }
    const pie = document.querySelector('main footer')
    return { sobran, pie: pie && visible(pie) ? pie.textContent : null, fondo: getComputedStyle(document.body).backgroundColor }
  })
  if (visibles.sobran.length) fallos.push(`En papel salen elementos de pantalla: ${visibles.sobran.join(', ')}`)
  if (!visibles.pie?.includes('StatsBomb Open Data') || !/\d{4}/.test(visibles.pie)) {
    fallos.push(`El pie no lleva la fuente y la fecha: «${visibles.pie}»`)
  }
  if (visibles.fondo !== 'rgb(255, 255, 255)') fallos.push(`El fondo no es blanco: ${visibles.fondo}`)

  // Captura de la primera página: el área útil, en medios de impresión.
  await pagina.screenshot({ path: `${destino}informe-pdf.png` })

  const pdf = await pagina.pdf({ preferCSSPageSize: true, printBackground: true })
  await writeFile(`${destino}informe-pdf.pdf`, pdf)
  const hojas = (pdf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) ?? []).length
  console.log(`Informe PDF: ${hojas} hojas A4 en ${destino}informe-pdf.pdf`)
  if (hojas < 1 || hojas > MAX_HOJAS) fallos.push(`El PDF tiene ${hojas} hojas (máximo ${MAX_HOJAS})`)
  const medida = /\/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]/.exec(pdf.toString('latin1'))
  if (medida && (Math.abs(medida[1] - 595) > 2 || Math.abs(medida[2] - 842) > 2)) {
    fallos.push(`El PDF no es A4 vertical (${medida[1]} × ${medida[2]} pt)`)
  }
} finally {
  await navegador?.close()
  await servidor.close()
}

if (fallos.length) {
  console.error(fallos.join('\n'))
  process.exit(1)
}
