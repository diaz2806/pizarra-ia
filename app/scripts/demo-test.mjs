// Prueba del modo estático: exporta la final con T701, la sirve y recorre la app con
// `VITE_MODO=estatico` (Inicio, Partido, Replay, Pregunta y Jugador). No guarda capturas.
import { rmSync } from 'node:fs'

import { chromium } from '@playwright/test'

import { exportarPrueba, recorrer, servirDemo } from './demo.mjs'

const carpeta = exportarPrueba()
const { servidor, base } = await servirDemo(carpeta)
let navegador
let fallo
try {
  navegador = await chromium.launch()
  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 390, height: 844 },
  ]) {
    const pagina = await navegador.newPage({ viewport })
    await recorrer(pagina, base)
    await pagina.close()
  }
} catch (error) {
  fallo = error
} finally {
  await navegador?.close()
  await servidor.close()
  rmSync(carpeta, { recursive: true, force: true })
}
if (fallo) {
  console.error(fallo)
  process.exit(1)
}
console.log('Demo estática: recorrido correcto en escritorio y móvil.')
