// T1901 · Pasa axe-core (@axe-core/playwright) por las páginas de la app, con los mocks (sin
// API ni base de datos), y escribe docs/accesibilidad.md: una tabla por página con cada regla
// incumplida, su gravedad y cuántos elementos la incumplen, y el total por gravedad.
// T2601: en escritorio, tableta y móvil, más Compartir, el informe impreso y el modo televisión.
// Sale con error si hay algún critical o serious; los moderate y minor solo se informan.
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
// T2601 · Tres pantallas: escritorio, tableta y móvil (mismas medidas que `captura.mjs`).
const PANTALLAS = [
  ['Escritorio', { width: 1440, height: 900 }],
  ['Tableta', { width: 768, height: 1024 }],
  ['Móvil', { width: 390, height: 844 }],
]

// Estados que no son una página sin más: se preparan antes de medir. `preparar` recibe la página.
const ESCENAS = [
  [
    'Compartir (respuesta verificada)',
    '/partido/3943043',
    async (pagina) => {
      const pestana = pagina.getByRole('tablist', { name: 'Secciones' }).getByRole('tab', { name: 'Pregunta' })
      if (await pestana.isVisible()) await pestana.click()
      await pagina.getByRole('button', { name: '¿Cómo presionó cada selección?' }).click()
      const chat = pagina.getByLabel('Conversación')
      await chat.getByText('Revisado: verificado').waitFor({ timeout: 20_000 })
      await chat.getByRole('button', { name: 'Compartir' }).waitFor()
    },
  ],
  [
    'Informe impreso',
    '/partido/3943043/informe',
    async (pagina) => {
      await pagina.getByRole('heading', { name: 'Momentos clave' }).waitFor({ timeout: 15_000 })
      await pagina.emulateMedia({ media: 'print' })
    },
  ],
  [
    'Modo televisión',
    '/partido/3943043?minuto=73',
    async (pagina) => {
      await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })
      await pagina.keyboard.press('f')
      await pagina.locator('[data-modo-tele]').waitFor({ timeout: 5000 })
      await pagina.waitForTimeout(800)
    },
  ],
]

const salida = fileURLToPath(new URL('../../docs/accesibilidad.md', import.meta.url))
const raiz = fileURLToPath(new URL('..', import.meta.url))

// Las pruebas no dependen de la API aunque el entorno la tenga configurada.
process.env.VITE_API_URL = ''
const servidor = await createServer({ root: raiz, server: { port: 5198, strictPort: false } })
await servidor.listen()
const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')

const resultados = [] // { pantalla, nombre, ruta, reglas: [{ id, gravedad, elementos, ayuda }] }
let navegador
try {
  navegador = await chromium.launch()
  for (const [pantalla, viewport] of PANTALLAS) {
    const trabajos = [...PAGINAS.map(([n, r]) => [n, r, null]), ...ESCENAS]
    for (const [nombre, ruta, preparar] of trabajos) {
      // axe exige una página creada desde un contexto (browser.newContext), no con browser.newPage.
      const contexto = await navegador.newContext({ viewport })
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
      if (preparar) await preparar(pagina)
      const { violations } = await new AxeBuilder({ page: pagina })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'])
        .analyze()
      resultados.push({
        pantalla,
        nombre,
        ruta,
        reglas: violations
          .map((v) => ({ id: v.id, gravedad: v.impact ?? 'minor', elementos: v.nodes.length, ayuda: v.help }))
          .sort((a, b) => GRAVEDADES.indexOf(a.gravedad) - GRAVEDADES.indexOf(b.gravedad) || a.id.localeCompare(b.id)),
      })
      console.log(`${pantalla} · ${nombre}: ${violations.length} reglas incumplidas`)
      for (const v of violations) {
        for (const nodo of v.nodes) console.log(`    ${v.id}: ${nodo.target.join(' ')} · ${nodo.html.slice(0, 140)}`)
      }
      await contexto.close()
    }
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
const medidas = PANTALLAS.map(([n, v]) => `${n.toLowerCase()} (${v.width} × ${v.height})`).join(', ')
const lineas = [
  '# Accesibilidad (axe)',
  '',
  `Generado el ${fecha} por \`npm --prefix app run accesibilidad\` (T1901, T2601), con axe-core sobre las páginas de la app con los datos de ejemplo (mocks), en ${medidas}. Reglas WCAG 2.0/2.1 A y AA y buenas prácticas. Además de las páginas, mide tres estados: Compartir (respuesta verificada en el chat), el informe en medios de impresión y el modo televisión.`,
  '',
  'El script sale con error si hay algún fallo critical o serious (así lo usa el CI); los moderate y minor solo se informan.',
  '',
  'Decisión (T2601): va al CI (job `app`, tras el build) con el umbral «0 critical y 0 serious». Reutiliza Chromium, ya instalado para los tests, y los mocks, sin API ni base de datos; el coste es el de recorrer 13 pantallas × 3 tamaños (unos minutos).',
  '',
  'Arreglado en esta pasada: `region` (la barra de pestañas del móvil va ahora dentro de un `nav` y los controles del modo televisión en una sección con nombre) y `scrollable-region-focusable` (las tablas con desplazamiento horizontal en móvil son enfocables con el teclado).',
  '',
  'Lo que axe no puede decir (orden de lectura, anuncios con un lector de pantalla real) queda pendiente de Alberto en `docs/entrega-pendiente.md`.',
  '',
  '## Total de fallos por gravedad',
  '',
  '| Gravedad | Reglas incumplidas | Elementos |',
  '| --- | ---: | ---: |',
  ...GRAVEDADES.map((g) => `| ${g} | ${total[g].reglas} | ${total[g].elementos} |`),
  '',
  'Las reglas se cuentan una vez por página y pantalla; los elementos, todos los que las incumplen.',
]
for (const [pantalla, viewport] of PANTALLAS) {
  lineas.push('', `# ${pantalla} (${viewport.width} × ${viewport.height})`)
  for (const { nombre, ruta, reglas } of resultados.filter((r) => r.pantalla === pantalla)) {
    lineas.push('', `## ${nombre}`, '', `Ruta: \`${ruta}\``, '')
    if (!reglas.length) {
      lineas.push('Sin fallos.')
      continue
    }
    lineas.push('| Regla | Gravedad | Elementos |', '| --- | --- | ---: |')
    for (const r of reglas) lineas.push(`| \`${r.id}\` (${r.ayuda}) | ${r.gravedad} | ${r.elementos} |`)
  }
}
await mkdir(fileURLToPath(new URL('../../docs/', import.meta.url)), { recursive: true })
await writeFile(salida, lineas.join('\n') + '\n', 'utf8')
console.log(`Informe en ${salida}`)

// Umbral del CI: 0 critical y 0 serious.
if (total.critical.reglas + total.serious.reglas > 0) {
  console.error('Hay fallos critical o serious de accesibilidad: ver docs/accesibilidad.md')
  process.exitCode = 1
}
