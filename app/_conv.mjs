import { readFileSync, writeFileSync } from 'node:fs'
import { chromium } from '@playwright/test'

const trabajos = [
  ['compartir-respuesta-1440', 'compartir-respuesta', 480],
  ['jugador-mapa-calor-escritorio', 'jugador-mapa-calor', 640],
  ['mi-partido-comprobacion-escritorio', 'mi-partido-comprobacion', 640],
  ['inicio-dato-torneo-escritorio', 'dato-torneo', 900],
]
const navegador = await chromium.launch()
const pagina = await navegador.newPage()
for (const [origen, destino, ancho] of trabajos) {
  const png = readFileSync(`capturas/${origen}.png`).toString('base64')
  const base64 = await pagina.evaluate(
    async ([png, ancho]) => {
      const img = new Image()
      img.src = `data:image/png;base64,${png}`
      await img.decode()
      const c = document.createElement('canvas')
      c.width = ancho
      c.height = Math.round((img.height * ancho) / img.width)
      const x = c.getContext('2d')
      x.imageSmoothingQuality = 'high'
      x.drawImage(img, 0, 0, c.width, c.height)
      let q = 0.85
      let d
      do {
        d = c.toDataURL('image/webp', q)
        q -= 0.05
      } while (d.length * 0.75 > 38000 && q > 0.2)
      return d.split(',')[1]
    },
    [png, ancho],
  )
  const bytes = Buffer.from(base64, 'base64')
  writeFileSync(`../docs/img/${destino}.webp`, bytes)
  console.log(destino, bytes.length)
}
await navegador.close()
