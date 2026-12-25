// T2301 · Mide el rendimiento de Inicio, Partido y Jugador y escribe docs/rendimiento.md.
// Construye la app (build de producción, con los datos de ejemplo: la demo estática necesita
// `app/public/demo`, que sale de Gold y no está en el repo), la sirve con `vite preview` y,
// en móvil con la CPU ralentizada ×4 (CDP `Emulation.setCPUThrottlingRate`), mide:
//   - LCP y CLS con `PerformanceObserver`;
//   - el JS y CSS que se cargan al abrir la página.
// Cada página se mide varias veces y se queda la mediana. Si el documento ya tiene un bloque
// entre `<!-- antes -->` y `<!-- /antes -->` (la medición previa a un arreglo), se conserva.
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { chromium, devices } from '@playwright/test'
import { build, preview } from 'vite'

const PAGINAS = [
  ['Inicio', '/'],
  ['Partido', '/partido/3943043'],
  ['Jugador', '/partido/3943043/jugador/6685'],
]
const UMBRAL_LCP = 2500 // ms
const UMBRAL_CLS = 0.1
const REPETICIONES = 3
const CPU = 4

const raiz = fileURLToPath(new URL('..', import.meta.url))
const salida = fileURLToPath(new URL('../../docs/rendimiento.md', import.meta.url))

const mediana = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)]
const kb = (bytes) => (bytes / 1024).toFixed(1)

async function medir(navegador, url) {
  const contexto = await navegador.newContext({ ...devices['Pixel 7'] })
  const pagina = await contexto.newPage()
  const cdp = await contexto.newCDPSession(pagina)
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU })
  await pagina.addInitScript(() => {
    window.__rend = { lcp: 0, cls: 0, desplazados: [] }
    new PerformanceObserver((lista) => {
      for (const e of lista.getEntries()) window.__rend.lcp = e.startTime
    }).observe({ type: 'largest-contentful-paint', buffered: true })
    new PerformanceObserver((lista) => {
      for (const e of lista.getEntries()) {
        if (e.hadRecentInput) continue
        window.__rend.cls += e.value
        const n = e.sources?.[0]?.node
        window.__rend.desplazados.push(`${n?.nodeName ?? '?'}.${String(n?.className ?? '').slice(0, 40)} ${e.value.toFixed(3)}`)
      }
    }).observe({ type: 'layout-shift', buffered: true })
  })
  const recursos = { js: { n: 0, bytes: 0 }, css: { n: 0, bytes: 0 } }
  const pendientes = []
  pagina.on('response', (r) => {
    const tipo = r.request().resourceType()
    const clave = tipo === 'script' ? 'js' : tipo === 'stylesheet' ? 'css' : null
    if (!clave) return
    pendientes.push(
      r.body().then((b) => {
        recursos[clave].n += 1
        recursos[clave].bytes += b.length
      }),
    )
  })
  await pagina.goto(url, { waitUntil: 'networkidle' })
  await pagina.locator('h1').first().waitFor({ state: 'attached', timeout: 20_000 })
  await pagina.evaluate(() => document.fonts.ready)
  await pagina.waitForTimeout(2500)
  await Promise.all(pendientes)
  const { lcp, cls, desplazados } = await pagina.evaluate(() => window.__rend)
  // `--detalle` enseña qué elementos se desplazan (para saber qué arreglar).
  if (process.argv.includes('--detalle')) console.log('  desplazados:', desplazados.join(' | '))
  await contexto.close()
  return { lcp, cls, recursos }
}

const dir = await mkdtemp(join(tmpdir(), 'pizarra-rendimiento-'))
let servidor
let navegador
const resultados = []
try {
  // Los datos de ejemplo, aunque el entorno tenga la API configurada.
  process.env.VITE_API_URL = ''
  delete process.env.VITE_MODO
  process.env.VITE_BASE = '/'
  await build({ root: raiz, logLevel: 'warn', build: { outDir: dir, emptyOutDir: true } })
  servidor = await preview({ root: raiz, build: { outDir: dir }, preview: { port: 4198, strictPort: false } })
  const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
  navegador = await chromium.launch()
  for (const [nombre, ruta] of PAGINAS) {
    const muestras = []
    for (let i = 0; i < REPETICIONES; i++) muestras.push(await medir(navegador, base + ruta))
    const r = {
      nombre,
      ruta,
      lcp: mediana(muestras.map((m) => m.lcp)),
      cls: mediana(muestras.map((m) => m.cls)),
      js: muestras[0].recursos.js,
      css: muestras[0].recursos.css,
    }
    resultados.push(r)
    console.log(`${nombre}: LCP ${Math.round(r.lcp)} ms · CLS ${r.cls.toFixed(3)} · JS ${kb(r.js.bytes)} KB · CSS ${kb(r.css.bytes)} KB`)
  }
} finally {
  await navegador?.close()
  await servidor?.close()
  await rm(dir, { recursive: true, force: true })
}

let antes = ''
try {
  const previo = await readFile(salida, 'utf8')
  antes = previo.match(/<!-- antes -->[\s\S]*?<!-- \/antes -->/)?.[0] ?? ''
} catch {
  // Primera medición: no hay documento previo.
}

const estado = (r) => (r.lcp <= UMBRAL_LCP && r.cls <= UMBRAL_CLS ? 'sí' : 'no')
const fecha = new Date().toISOString().slice(0, 10)
const lineas = [
  '# Rendimiento de la demo',
  '',
  `Generado el ${fecha} por \`npm --prefix app run rendimiento\` (T2301). Móvil (Pixel 7) con la CPU ralentizada ×${CPU} (CDP \`Emulation.setCPUThrottlingRate\`), build de producción con los datos de ejemplo servido con \`vite preview\`. Mediana de ${REPETICIONES} cargas por página.`,
  '',
  `Umbrales: LCP ≤ ${UMBRAL_LCP / 1000} s y CLS ≤ ${UMBRAL_CLS}.`,
  '',
  '## Resultado actual',
  '',
  '| Página | Ruta | LCP (ms) | CLS | JS (ficheros · KB) | CSS (ficheros · KB) | Cumple |',
  '| --- | --- | ---: | ---: | ---: | ---: | :---: |',
  ...resultados.map(
    (r) =>
      `| ${r.nombre} | \`${r.ruta}\` | ${Math.round(r.lcp)} | ${r.cls.toFixed(3)} | ${r.js.n} · ${kb(r.js.bytes)} | ${r.css.n} · ${kb(r.css.bytes)} | ${estado(r)} |`,
  ),
  '',
  '## Balón en el replay',
  '',
  'Fotogramas por segundo del balón a ×30, medidos por `npm --prefix app run captura` (`captura.mjs`, que avisa si baja de 50). Última medición, el 25/12/2026 sobre `pre-deploy` (#247, ya anotada en `docs/revision-visual.md`):',
  '',
  '| Ancho | fps | Objetivo (≥ 50) |',
  '| ---: | ---: | :---: |',
  '| 1440 px | 60 | sí |',
  '| 1024 px | 60 | sí |',
  '| 390 px | 60 | sí |',
  '',
  'Las tres anchuras cumplen. Es la medición con el navegador de pruebas en un portátil, sin CPU ralentizada, así que no es un dato de un móvil real; si importa, el siguiente paso es medir en un dispositivo.',
]
if (antes) lineas.push('', antes)
await mkdir(fileURLToPath(new URL('../../docs/', import.meta.url)), { recursive: true })
await writeFile(salida, lineas.join('\n') + '\n', 'utf8')
console.log(`Informe en ${salida}`)
