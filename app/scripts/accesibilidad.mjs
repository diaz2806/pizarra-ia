// T1901 · Pasa axe-core (@axe-core/playwright) por las páginas de la app, con los mocks (sin
// API ni base de datos), y escribe docs/accesibilidad.md: una tabla por página con cada regla
// incumplida, su gravedad y cuántos elementos la incumplen, y el total por gravedad.
// No arregla nada (eso es la T1902) y no falla por los incumplimientos: solo informa.
import { mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

import AxeBuilder from '@axe-core/playwright'
import { chromium } from '@playwright/test'
import { createServer } from 'vite'

// Mismas páginas y rutas que `captura.mjs` (ahí no se exportan: ese script se ejecuta al importarlo).
const PAGINAS = [
  ['Inicio', '/'],
  ['Partido', '/partido/3943043'],
  ['Jugador', '/partido/3943043/jugador/6685'],
  ['Torneo', '/torneo'],
  ['Comparar', '/partido/3943043/comparar/6685/10955'],
  ['Selección', '/seleccion/Spain'],
  ['Rival', '/seleccion/Spain/rival'],
  ['Informe', '/partido/3943043/informe'],
  ['Mi partido', '/mi-partido'],
  ['Cómo funciona', '/como-funciona'],
]
const GRAVEDADES = ['critical', 'serious', 'moderate', 'minor']
const VIEWPORT = { width: 1440, height: 900 }

const salida = fileURLToPath(new URL('../../docs/accesibilidad.md', import.meta.url))
const raiz = fileURLToPath(new URL('..', import.meta.url))

// Las pruebas no dependen de la API aunque el entorno la tenga configurada.
process.env.VITE_API_URL = ''
const servidor = await createServer({ root: raiz, server: { port: 5198, strictPort: false } })
await servidor.listen()
const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')

const resultados = [] // { nombre, ruta, reglas: [{ id, gravedad, elementos, ayuda }] }
let navegador
try {
  navegador = await chromium.launch()
  for (const [nombre, ruta] of PAGINAS) {
    // axe exige una página creada desde un contexto (browser.newContext), no con browser.newPage.
    const contexto = await navegador.newContext({ viewport: VIEWPORT })
    const pagina = await contexto.newPage()
    await pagina.goto(base + ruta, { waitUntil: 'networkidle' })
    await pagina.locator('h1').first().waitFor({ state: 'attached', timeout: 15_000 })
    await pagina.evaluate(() => document.fonts.ready)
    if (nombre === 'Cómo funciona') {
      // Que se dibujen los diagramas y acaben las animaciones antes de medir.
      for (const bloque of await pagina.locator('section[data-bloque]').all()) {
        await bloque.scrollIntoViewIfNeeded()
        await pagina.waitForTimeout(300)
      }
      await pagina.locator('[data-paso="4"]').waitFor({ timeout: 15_000 })
      await pagina.waitForTimeout(3000)
      await pagina.evaluate(() => window.scrollTo(0, 0))
    } else {
      await pagina.waitForTimeout(500)
    }
    const { violations } = await new AxeBuilder({ page: pagina })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'])
      .analyze()
    resultados.push({
      nombre,
      ruta,
      reglas: violations
        .map((v) => ({ id: v.id, gravedad: v.impact ?? 'minor', elementos: v.nodes.length, ayuda: v.help }))
        .sort((a, b) => GRAVEDADES.indexOf(a.gravedad) - GRAVEDADES.indexOf(b.gravedad) || a.id.localeCompare(b.id)),
    })
    console.log(`${nombre}: ${violations.length} reglas incumplidas`)
    await contexto.close()
  }
} finally {
  await navegador?.close()
  await servidor.close()
}

// Totales por gravedad: reglas incumplidas (sumadas por página) y elementos afectados.
const total = Object.fromEntries(GRAVEDADES.map((g) => [g, { reglas: 0, elementos: 0 }]))
for (const { reglas } of resultados) {
  for (const r of reglas) {
    total[r.gravedad].reglas += 1
    total[r.gravedad].elementos += r.elementos
  }
}

const fecha = new Date().toISOString().slice(0, 10)
const lineas = [
  '# Accesibilidad (axe)',
  '',
  `Generado el ${fecha} por \`npm --prefix app run accesibilidad\` (T1901), con axe-core sobre las páginas de la app con los datos de ejemplo (mocks), en escritorio (${VIEWPORT.width} × ${VIEWPORT.height}). Reglas WCAG 2.0/2.1 A y AA y buenas prácticas.`,
  '',
  '## Total de fallos por gravedad',
  '',
  '| Gravedad | Reglas incumplidas | Elementos |',
  '| --- | ---: | ---: |',
  ...GRAVEDADES.map((g) => `| ${g} | ${total[g].reglas} | ${total[g].elementos} |`),
  '',
  'Las reglas se cuentan una vez por página; los elementos, todos los que las incumplen.',
]
for (const { nombre, ruta, reglas } of resultados) {
  lineas.push('', `## ${nombre}`, '', `Ruta: \`${ruta}\``, '')
  if (!reglas.length) {
    lineas.push('Sin fallos.')
    continue
  }
  lineas.push('| Regla | Gravedad | Elementos |', '| --- | --- | ---: |')
  for (const r of reglas) lineas.push(`| \`${r.id}\` (${r.ayuda}) | ${r.gravedad} | ${r.elementos} |`)
}
await mkdir(fileURLToPath(new URL('../../docs/', import.meta.url)), { recursive: true })
await writeFile(salida, lineas.join('\n') + '\n', 'utf8')
console.log(`Informe en ${salida}`)
