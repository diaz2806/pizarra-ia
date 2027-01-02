// Guarda en app/capturas/ un PNG de cada ruta en escritorio, tableta y móvil, con los
// datos de ejemplo. Falla si alguna pantalla tiene scroll horizontal o errores.
import { rmSync } from 'node:fs'
import { mkdir, readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'
import { createServer } from 'vite'

import { esperarAnimaciones, exportarPrueba, recorrer, servirDemo } from './demo.mjs'

const RUTAS = {
  inicio: '/',
  partido: '/partido/3943043',
  informe: '/partido/3943043/informe',
  // Oyarzabal: suplente de España que marcó el gol de la victoria.
  jugador: '/partido/3943043/jugador/6685',
  // T1004: Oyarzabal (España) frente a Kane (Inglaterra).
  comparar: '/partido/3943043/comparar/6685/10955',
  camisetas: '/camisetas',
  // T1101: capturas `como-funciona-*`.
  'como-funciona': '/como-funciona',
  seleccion: '/seleccion/Spain',
  rival: '/seleccion/Spain/rival',
  preparar: '/rival?propia=Spain&rival=England',
  torneo: '/torneo',
  // T3003 (ADR 0016): el selector de torneo en Inicio y en Torneo, con la Copa América.
  'inicio-copa-america': '/?torneo=copa_america2024',
  'torneo-copa-america': '/torneo?torneo=copa_america2024',
  // T1302: capturas `mi-partido-*` (vacío y, con `miPartido`, el resto de estados).
  'mi-partido': '/mi-partido',
  // T1303: un partido subido con equipos que no están en `estilos/selecciones` (dos clubes
  // inventados): colores por defecto, escudo genérico, siglas por iniciales y la franja.
  'partido-subido': '/partido/2000000002',
  'informe-subido': '/partido/2000000002/informe',
  // T1402: un partido de Wyscout, sin xG: las tarjetas de xG dicen que falta, no ponen 0.
  'mi-partido-wyscout-sin-xg': '/partido/2000000003',
  // T2601: un partido decidido en los penaltis: «(4–5 pen.)» bajo el resultado.
  'partido-tanda': '/partido/2000000004',
  // T2903 (ADR 0015): la lista de directos y un partido a mitad (2H, 63'), con mocks.
  'directo-lista': '/directo',
  'directo-partido': '/directo/2100000001',
  // T2303: una ruta desconocida (captura `no-encontrada`); `sin-conexion` va en `sinConexion()`.
  'no-encontrada': '/jugada/que-no-existe',
}
const PANTALLAS = {
  escritorio: { width: 1440, height: 900 },
  tableta: { width: 1024, height: 768 },
  movil: { width: 390, height: 844 },
}

// Atajos del replay solo con teclado (T905): Espacio alterna play/pausa sin hacer scroll,
// ←/→ mueven un minuto, y ni Espacio ni flechas actúan con el foco en un botón/pestaña.
async function atajos(pagina, fallos) {
  const donde = `${pagina.viewportSize().width} px`
  // Pulsar en la barra lleva a ese minuto: al 89 % de 90 minutos, el 80'.
  const barra = pagina.locator('[aria-label="Ir a un minuto del partido"]')
  const caja = await barra.boundingBox()
  await pagina.mouse.click(caja.x + caja.width * 0.89, caja.y + caja.height / 2)
  await pagina.waitForFunction(
    () => /^8[01]'$/.test(document.querySelector('[aria-label="Ir a un minuto del partido"]').getAttribute('aria-valuetext')),
    undefined,
    { timeout: 10_000 },
  ).catch(async () => {
    throw new Error(`Barra (${donde}): pulsar al 89 % no lleva al 80' (${await barra.getAttribute('aria-valuetext')})`)
  })
  await pagina.mouse.click(caja.x + 2, caja.y + caja.height / 2) // y de vuelta al principio
  const reloj = () => pagina.locator('[aria-label="Ir a un minuto del partido"]').getAttribute('aria-valuetext')
  const play = () => pagina.getByRole('group', { name: 'Replay' }).getByRole('button').first().getAttribute('aria-label')
  await pagina.evaluate(() => {
    document.activeElement?.blur()
    window.scrollTo(0, 0)
  })
  const antes = await play()
  await pagina.keyboard.press('Space')
  const durante = await play()
  const scroll = await pagina.evaluate(() => window.scrollY)
  await pagina.keyboard.press('Space')
  const despues = await play()
  if (antes !== 'Reproducir' || durante !== 'Pausar' || despues !== 'Reproducir') {
    fallos.push(`Espacio no alterna play/pausa (${donde}): ${antes} → ${durante} → ${despues}`)
  }
  if (scroll !== 0) fallos.push(`Espacio hace scroll en el replay (${donde}): ${scroll} px`)

  const t0 = await reloj()
  await pagina.keyboard.press('ArrowRight')
  const t1 = await reloj()
  await pagina.keyboard.press('ArrowLeft')
  const t2 = await reloj()
  if (t0 === t1 || t1 === t2) fallos.push(`←/→ no mueven el replay un minuto (${donde}): ${t0} → ${t1} → ${t2}`)

  // Con el foco en el botón de play, Espacio lo pulsa una vez (no dos).
  const boton = pagina.getByRole('group', { name: 'Replay' }).getByRole('button').first()
  await boton.focus()
  await pagina.keyboard.press('Space')
  const unaVez = await play()
  await pagina.keyboard.press('Space')
  if (unaVez !== 'Pausar') fallos.push(`Espacio sobre el botón de play duplica la acción (${donde}): ${unaVez}`)
  if ((await play()) !== 'Reproducir') fallos.push(`Espacio sobre el botón de play no lo pausa (${donde})`)
  await pagina.evaluate(() => document.activeElement?.blur())
}

// La «Vista 360» (T3204, ADR 0018): el interruptor pinta la foto del evento actual (compañeros y
// rivales con su color, un solo actor, el área visible), un evento sin foto deja la última con
// menos opacidad y la nota, y con `prefers-reduced-motion` no hay fundido. Se mueve el replay
// hacia atrás de minuto en minuto y, al acabar, se devuelve al minuto de partida.
async function vista360(pagina, capturar) {
  const donde = `${pagina.viewportSize().width} px`
  const interruptor = pagina.getByRole('group', { name: 'Vista' }).getByRole('button', { name: 'Vista 360' })
  if ((await interruptor.count()) !== 1) throw new Error(`Vista 360 (${donde}): falta el interruptor`)
  if ((await pagina.locator('[data-vista360]').count()) !== 0) throw new Error(`Vista 360 (${donde}): se pinta sin pulsar el interruptor`)
  let atras = 0
  const retroceder = async () => {
    await pagina.evaluate(() => document.activeElement?.blur())
    await pagina.keyboard.press('ArrowLeft')
    atras += 1
  }
  await interruptor.click()
  if ((await interruptor.getAttribute('aria-pressed')) !== 'true') throw new Error(`Vista 360 (${donde}): el interruptor no queda pulsado`)

  const foto = pagina.locator('[data-foto-360]:not([data-atenuada])')
  const hay = async () => {
    try {
      await foto.last().waitFor({ state: 'attached', timeout: 700 })
      return true
    } catch {
      return false
    }
  }
  for (let i = 0; i < 20 && !(await hay()); i += 1) await retroceder()
  if (!(await hay())) throw new Error(`Vista 360 (${donde}): ninguna foto en 20 minutos`)
  const nueva = foto.last()
  const lados = (lado) => nueva.locator(`[data-lado=${lado}]`).count()
  if ((await lados('companero')) < 5 || (await lados('rival')) < 5) throw new Error(`Vista 360 (${donde}): faltan compañeros o rivales`)
  if ((await nueva.locator('circle[class*="actor360"]').count()) !== 1) throw new Error(`Vista 360 (${donde}): no hay exactamente un actor resaltado`)
  if ((await nueva.locator('path[class*="fueraDeCamara"]').count()) !== 1) throw new Error(`Vista 360 (${donde}): falta el área visible`)
  // Sin la zona de toque invisible de cada punto.
  const colores = await nueva
    .locator('[data-lado] circle[fill]:not([fill="transparent"])')
    .evaluateAll((cs) => new Set(cs.map((c) => c.getAttribute('fill'))).size)
  if (colores !== 2) throw new Error(`Vista 360 (${donde}): los dos equipos no tienen dos colores (${colores})`)
  // Solo los puntos con nombre (actor y porteros) llevan título; el resto, ninguno.
  const titulos = await nueva.locator('[data-lado] > title').allTextContents()
  if (titulos.length < 1 || titulos.length > 3 || titulos.some((t) => !t.trim() || t.includes('·'))) {
    throw new Error(`Vista 360 (${donde}): los títulos de los puntos no son solo nombres (${titulos.join(', ')})`)
  }
  await capturar('360')

  // Fundido: con movimiento la foto entra con animación; con `prefers-reduced-motion`, sin ella.
  const animacion = () => pagina.locator('[data-foto-360]').last().evaluate((g) => getComputedStyle(g).animationName)
  if ((await animacion()) === 'none') throw new Error(`Vista 360 (${donde}): la transición entre fotos no se anima`)
  await pagina.emulateMedia({ reducedMotion: 'reduce' })
  await retroceder()
  await pagina.waitForTimeout(700)
  const quieta = await pagina.locator('[data-foto-360]:not([data-atenuada])').count()
  if (quieta > 0 && (await animacion()) !== 'none') throw new Error(`Vista 360 (${donde}): con reduced-motion la foto se anima`)
  await pagina.emulateMedia({ reducedMotion: 'no-preference' })

  // Un evento sin foto: queda la última, con menos opacidad, y la nota.
  const nota = pagina.locator('[data-sin-360]')
  for (let i = 0; i < 30 && (await nota.count()) === 0; i += 1) {
    await retroceder()
    await pagina.waitForTimeout(450)
  }
  if ((await nota.count()) === 0) throw new Error(`Vista 360 (${donde}): un evento sin foto no enseña la nota`)
  if (!(await nota.textContent())?.includes('Sin imagen 360 en este momento')) throw new Error(`Vista 360 (${donde}): la nota dice otra cosa`)
  if ((await pagina.locator('[data-foto-360][data-atenuada]').count()) !== 1) throw new Error(`Vista 360 (${donde}): sin foto no se queda la última atenuada`)
  await capturar('360-sin-imagen')

  await interruptor.click()
  if ((await pagina.locator('[data-vista360]').count()) !== 0) throw new Error(`Vista 360 (${donde}): sigue pintada con el interruptor apagado`)
  await pagina.evaluate(() => document.activeElement?.blur())
  for (let i = 0; i < atras; i += 1) await pagina.keyboard.press('ArrowRight')
}

// Recorre el replay de la final: un momento con pases, el instante del primer gol y,
// Seguimiento (ADR 0020): con `?seguimiento`, la final de ejemplo trae a los 22. Salen sin
// interruptor, con su nombre; encima, la presión y las líneas; debajo, las presiones del
// partido; y la capa «Colocación» sustituye a la red de pases.
async function seguimiento(pagina, base, capturar) {
  await pagina.goto(`${base}/partido/3943043?seguimiento`, { waitUntil: 'domcontentloaded' })
  const boton = (name) => pagina.getByRole('button', { name, exact: true })
  await boton('Reproducir').click()
  const visibles = () =>
    pagina.waitForFunction(
      () => [...document.querySelectorAll('[data-capa="seguimiento"] g[data-lado]')].filter((g) => g.style.display !== 'none').length >= 22,
      undefined,
      { timeout: 10_000 },
    )
  await visibles()
  await boton('Pausar').click()
  if ((await pagina.getByRole('button', { name: 'Vista 360', exact: true }).count()) !== 0) throw new Error('Seguimiento: no debería ofrecer la Vista 360')
  if ((await boton('Red de pases').count()) !== 0) throw new Error('Seguimiento: la red de pases debería ser «Colocación»')
  const nombres = await pagina.locator('[data-capa="seguimiento"] g[data-lado] > title').allTextContents()
  if (!nombres.includes('Lamine Yamal')) throw new Error('Seguimiento: los puntos no llevan el nombre del jugador')
  await pagina.waitForFunction(() => [...document.querySelectorAll('[data-presiona]')].some((l) => l.style.display !== 'none'), undefined, { timeout: 5000 })
  await boton('Líneas').click()
  await pagina.waitForFunction(() => [...document.querySelectorAll('[data-linea]')].filter((l) => l.style.display !== 'none').length >= 6, undefined, { timeout: 5000 })
  const presiones = pagina.getByRole('region', { name: 'Presiones del partido' }).getByRole('button')
  await presiones.first().waitFor({ timeout: 5000 })
  await capturar('seguimiento', true)
  // Los 22 en la vista estadio, con la grada al fondo.
  await boton('Estadio').click()
  await pagina.waitForTimeout(1000)
  await capturar('seguimiento-estadio')
  await boton('Estadio').click()
  // Espacios (de quién es cada trozo del campo) y estelas (los últimos 2 s de cada uno).
  await boton('Líneas').click()
  await boton('Espacios').click()
  await boton('Estelas').click()
  await boton('Reproducir').click()
  await pagina.waitForFunction(
    () => [...document.querySelectorAll('[data-espacios] rect')].filter((r) => r.style.display !== 'none').length >= 2000,
    undefined,
    { timeout: 5000 },
  )
  await pagina.waitForFunction(() => [...document.querySelectorAll('[data-estela]')].some((l) => l.style.display !== 'none'), undefined, { timeout: 5000 })
  await boton('Pausar').click()
  await capturar('espacios')
  // Lo que corrieron: tres destacados y una fila por jugador de cada selección.
  const fisico = pagina.locator('#panel-fisico')
  if ((await fisico.locator('li').count()) < 22) throw new Error('Físico: faltan jugadores')
  if ((await fisico.getByText('El más rápido').count()) !== 1) throw new Error('Físico: falta el más rápido')
  await presiones.first().click()
  await boton('Colocación').click()
  await boton('Con balón').click() // en el ejemplo, España siempre tiene el balón
  const colocados = pagina.locator('[data-capa="colocacion"] g[data-dorsal]')
  await colocados.first().waitFor({ timeout: 5000 })
  if ((await colocados.count()) !== 11) throw new Error(`Colocación: ${await colocados.count()} jugadores en vez de 11`)
  await pagina.getByText(/^\d(-\d)+$/).first().waitFor({ timeout: 5000 })
  await capturar('colocacion')
  // En Inicio, el último gol de la final con los 22, en bucle.
  await pagina.goto(`${base}/?seguimiento`, { waitUntil: 'domcontentloaded' })
  const jugada = pagina.locator('section[aria-labelledby="final-destacada"] figure svg')
  await jugada.waitFor({ timeout: 10_000 })
  const posicion = () => pagina.locator('section[aria-labelledby="final-destacada"] figure g[transform]').first().getAttribute('transform')
  const antes = await posicion()
  await pagina.waitForTimeout(700)
  if (antes === (await posicion())) throw new Error('Jugada destacada: los jugadores no se mueven')
  await capturar('inicio-jugada')
  // En la página del jugador: por dónde anduvo y lo que corrió.
  await pagina.goto(`${base}/partido/3943043/jugador/6685?seguimiento`, { waitUntil: 'domcontentloaded' })
  const porDonde = pagina.locator('section[aria-labelledby="por-donde"]')
  await porDonde.waitFor({ timeout: 10_000 })
  if ((await porDonde.locator('li').count()) !== 3) throw new Error('Por dónde anduvo: faltan las cifras de lo que corrió')
  await capturar('jugador-calor', true)
}

// al terminar, las capas Tiros y Red de pases.
async function replay(pagina, capturar) {
  const boton = (name) => pagina.getByRole('button', { name, exact: true })
  const marcador = () => pagina.locator('h1').first().textContent()
  const minuto = async (tecla, veces = 1) => {
    for (let i = 0; i < veces; i += 1) await pagina.keyboard.press(tecla)
  }

  await boton('Reproducir').click()
  await boton('Pausar').click()
  await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })

  await atajos(pagina, fallos)

  await minuto('ArrowRight', 14)
  await capturar('pases')

  // El balón (T803): a mitad del replay y con el replay en marcha (a ×10: la estela mide 5 s de juego).
  await boton('×10').click()
  await boton('Reproducir').click()
  const etiqueta = pagina.locator('svg text[class*="etiquetaBalon"]')
  await pagina.waitForFunction(
    () => document.querySelector('svg text[class*="etiquetaBalon"]')?.textContent,
    undefined,
    { timeout: 10_000 },
  )
  // Espera a que el balón vaya de camino: una estela de al menos 4 tramos y 10 unidades de largo.
  await pagina.waitForFunction(
    () => {
      const tramos = [...document.querySelectorAll('svg line[class*="estela"]')].filter(
        (tramo) => Number(tramo.getAttribute('opacity')) > 0,
      )
      const largo = tramos.reduce(
        (suma, tramo) =>
          suma +
          Math.hypot(
            tramo.getAttribute('x2') - tramo.getAttribute('x1'),
            tramo.getAttribute('y2') - tramo.getAttribute('y1'),
          ),
        0,
      )
      return tramos.length >= 4 && largo >= 10
    },
    undefined,
    { polling: 'raf', timeout: 30_000 },
  )
  await capturar('balon', false, true)
  if (!(await etiqueta.textContent())) throw new Error('El balón no lleva la etiqueta de quien lo tiene')
  // Rendimiento a ×30: fotogramas por segundo durante 3 s y movimientos distintos del balón.
  await boton('×30').click()
  const medida = await pagina.evaluate(
    () =>
      new Promise((resolver) => {
        const inicio = performance.now()
        const posiciones = new Set()
        let fotogramas = 0
        requestAnimationFrame(function contar(ahora) {
          fotogramas += 1
          posiciones.add(document.querySelector('[data-balon]')?.getAttribute('transform'))
          if (ahora - inicio < 3000) requestAnimationFrame(contar)
          else resolver({ fps: (fotogramas * 1000) / (ahora - inicio), posiciones: posiciones.size })
        })
      }),
  )
  console.log(`Balón a ×30 (${pagina.viewportSize().width} px): ${medida.fps.toFixed(1)} fps, ${medida.posiciones} posiciones`)
  if (medida.fps < 50) console.warn(`AVISO: el balón va a ${medida.fps.toFixed(1)} fps a ×30 (< 50)`)
  if (medida.posiciones < 10) throw new Error('El balón no se mueve durante el replay')
  await boton('Pausar').click()

  // Los saltos no reproducen la secuencia del gol: el marcador cambia al instante.
  for (let i = 0; i < 60 && !(await marcador()).includes('España 1'); i += 1) {
    await minuto('ArrowRight')
  }
  await minuto('ArrowLeft')
  // El gol (T802): se reproduce en directo y la secuencia de ~1,2 s se congela en su fotograma
  // central. La marca `cifra` deja pasar el temporizador de la cifra (0,9 s) y retiene solo el
  // del final: el marcador ya dice 1-0 y la secuencia sigue activa. Luego `getAnimations()` pausa
  // las animaciones CSS: la jugada a 0,6 s (pase y tiro trazados, destello a medias) y el giro
  // del marcador a 0,25 s (la cifra a medio girar).
  await pagina.evaluate(() => sessionStorage.setItem('pizarra:congela-gol', 'cifra'))
  await boton('Reproducir').click()
  await pagina.locator('[data-gol-activo]').waitFor({ state: 'attached', timeout: 30_000 })
  await pagina.waitForFunction(() => document.querySelector('h1').textContent.includes('España 1'), null, {
    timeout: 10_000,
  })
  await boton('Pausar').click()
  await pagina.evaluate(() => {
    for (const animacion of document.getAnimations()) {
      animacion.pause()
      animacion.currentTime = animacion.animationName === 'giro' ? 250 : 600
    }
  })
  await capturar('gol')
  // El mismo gol en la vista estadio: la grada estalla y el borde se ilumina.
  await boton('Estadio').click()
  await pagina.waitForTimeout(1000)
  if ((await pagina.locator('[data-estadio]').count()) !== 1) throw new Error('Estadio: el campo no ha pasado a la vista estadio')
  await capturar('gol-estadio')
  await boton('Estadio').click()
  // La secuencia sigue su curso: el marcador cambia y la cola queda libre.
  await pagina.evaluate(() => sessionStorage.removeItem('pizarra:congela-gol'))
  await pagina.waitForFunction(() => document.querySelector('h1').textContent.includes('España 1'))
  await pagina.locator('[data-gol-activo]').waitFor({ state: 'detached', timeout: 5000 })

  await vista360(pagina, capturar)

  await minuto('ArrowRight', 60)
  const final = await marcador()
  if (final !== 'España 2, Inglaterra 1') throw new Error(`El replay acaba en «${final}»`)
  await boton('Tiros').click()
  await capturar('tiros')
  await boton('Red de pases').click()
  await pagina.locator('svg text', { hasText: /^16$/ }).waitFor()
  await capturar('red')
  // Cada jugador de la red lleva a su página del partido.
  const enlaces = pagina.getByRole('list', { name: /^Jugadores de / }).getByRole('link')
  if ((await enlaces.count()) < 11) throw new Error('La red de pases no enlaza a sus jugadores')
  if (!(await enlaces.first().getAttribute('href'))?.match(/^\/partido\/3943043\/jugador\/\d+$/)) {
    throw new Error('El enlace del jugador no apunta a su página')
  }

  // La capa Amenaza (T804): 96 zonas, la leyenda y el xT de cada una en su <title>.
  await boton('Amenaza').click()
  const zonas = pagina.locator('g[data-capa="amenaza"] rect')
  await zonas.first().waitFor({ timeout: 5000 })
  if ((await zonas.count()) !== 96) throw new Error('La capa Amenaza no pinta las 96 zonas')
  if (!(await zonas.first().locator('title').textContent())?.match(/: \d+,\d{2}$/)) {
    throw new Error('Las zonas de Amenaza no enseñan su xT con dos decimales')
  }
  await capturar('amenaza')
  await boton('Inglaterra').click()
  await capturar('amenaza-visitante')

  await vestuario(pagina, capturar)
}

// La página de jugador: cabecera, tarjetas de cifras con su fuente y el mapa de acciones,
// que se filtra por tipo.
async function paginaJugador(pagina, capturar) {
  const titulo = await pagina.locator('h1').first().textContent()
  if (!titulo?.includes('Oyarzabal')) throw new Error(`La página de jugador enseña «${titulo}»`)
  const tarjetas = pagina.getByRole('heading', { level: 3 })
  // 8 de cifras del partido y 2 de datos 360 (T3204): rivales superados por pase y presión al recibir.
  if ((await tarjetas.count()) !== 10) throw new Error('El jugador no tiene sus 8 + 2 tarjetas de cifras')
  const tarjetas360 = pagina.locator('[data-tarjetas-360]')
  if ((await tarjetas360.getByRole('heading', { level: 3 }).count()) !== 2) throw new Error('Faltan las tarjetas de datos 360')
  for (const nombre of ['Rivales superados por pase', 'Presión al recibir']) {
    if ((await tarjetas360.getByRole('heading', { name: nombre }).count()) !== 1) throw new Error(`Falta la tarjeta «${nombre}»`)
  }
  if ((await tarjetas360.getByLabel(/^Fuente: /).count()) !== 2) throw new Error('Las tarjetas 360 no llevan su ⓘ')
  await tarjetas360.scrollIntoViewIfNeeded()
  await capturar('360', true)
  if ((await pagina.getByLabel(/^Fuente: /).count()) < 11) throw new Error('Faltan los chips de fuente')

  const mapa = pagina.getByRole('img', { name: /^Mapa de acciones de .*Oyarzabal/ })
  await mapa.waitFor({ timeout: 5000 })
  const marcas = mapa.locator('title')
  const todas = await marcas.count()
  const pases = pagina.getByRole('button', { name: /^Pases \d+$/ })
  await pases.click()
  const sinPases = await marcas.count()
  if (!(sinPases > 0 && sinPases < todas)) throw new Error('El filtro de pases no cambia el mapa')
  await pases.click()
  if ((await marcas.count()) !== todas) throw new Error('El filtro de pases no vuelve a mostrarlos')
  await mapa.scrollIntoViewIfNeeded()
  await capturar('mapa', true)

  // Interruptor «Acciones | Calor» (T2002): la capa de calor respeta los filtros de tipo.
  await pagina.getByRole('button', { name: 'Calor', exact: true }).click()
  const calor = mapa.locator('[data-calor] rect')
  const celdas = await calor.count()
  if (celdas === 0) throw new Error('El mapa de calor no dibuja celdas')
  if ((await marcas.count()) !== 0) throw new Error('El calor sigue enseñando las acciones')
  if (!(await pagina.getByText('más acciones').isVisible())) throw new Error('Falta la leyenda del calor')
  await pases.click()
  if ((await calor.count()) === celdas) throw new Error('El filtro de pases no cambia el calor')
  await pases.click()
  await mapa.scrollIntoViewIfNeeded()
  await capturar('mapa-calor', true)
  await pagina.getByRole('button', { name: 'Acciones', exact: true }).click()
}

// El selector «Comparar con…» de la página de jugador (T1004): abre un diálogo con los
// jugadores agrupados por selección, sin el propio jugador; Esc lo cierra y devuelve el
// foco al botón; elegir a uno navega a la comparación.
async function selectorComparar(pagina, capturar) {
  const boton = pagina.getByRole('button', { name: 'Comparar con…' })
  await boton.click()
  const dialogo = pagina.getByRole('dialog', { name: 'Comparar con…' })
  await dialogo.waitFor({ timeout: 5000 })
  const grupos = dialogo.getByRole('heading', { level: 3 })
  await dialogo.getByRole('link').first().waitFor({ timeout: 5000 })
  if ((await grupos.count()) !== 2) throw new Error('El selector no agrupa por las dos selecciones')
  if (await dialogo.getByRole('link', { name: /Oyarzabal/ }).count()) {
    throw new Error('El selector ofrece comparar al jugador consigo mismo')
  }
  if ((await dialogo.getByRole('link').count()) < 10) throw new Error('El selector trae pocos jugadores')
  await capturar('selector')
  await pagina.keyboard.press('Escape')
  await dialogo.waitFor({ state: 'hidden', timeout: 2000 })
  if (!(await boton.evaluate((el) => el === document.activeElement))) {
    throw new Error('Al cerrar el selector con Esc el foco no vuelve al botón')
  }
  await boton.click()
  const kane = dialogo.getByRole('link', { name: /Harry Kane/ })
  await kane.waitFor({ timeout: 5000 })
  await kane.click()
  await pagina.waitForURL(/\/partido\/3943043\/comparar\/6685\/10955$/, { timeout: 5000 })
}

// La comparación: dos cabeceras, las 8 filas de cifras, y los dos mapas con su fuente, uno
// al lado del otro (apilados en móvil).
async function paginaComparar(pagina, capturar) {
  await pagina.getByRole('img', { name: /^Mapa de acciones de .*Oyarzabal/ }).waitFor({ timeout: 5000 })
  const mapas = pagina.getByRole('img', { name: /^Mapa de acciones de / })
  if ((await mapas.count()) !== 2) throw new Error('La comparación no tiene sus dos mapas')
  const [m1, m2] = await Promise.all([mapas.nth(0).boundingBox(), mapas.nth(1).boundingBox()])
  const apilados = m2.y > m1.y + m1.height / 2
  const movil = pagina.viewportSize().width <= 768
  if (apilados !== movil) {
    throw new Error(`Los mapas ${apilados ? 'están apilados' : 'están en columnas'} en ${pagina.viewportSize().width} px`)
  }
  if ((await pagina.getByRole('heading', { level: 2, name: /^Camiseta|Oyarzabal|Kane/ }).count()) < 2) {
    throw new Error('Faltan las cabeceras de los dos jugadores')
  }
  if ((await pagina.getByRole('img', { name: /^Camiseta de / }).count()) !== 2) {
    throw new Error('Faltan las camisetas')
  }
  const filas = pagina.getByRole('list').locator('li', { has: pagina.getByRole('img', { name: /Oyarzabal .*Kane/ }) })
  if ((await filas.count()) !== 8) throw new Error('La comparación no tiene sus 8 filas de cifras')
  if ((await pagina.getByLabel(/^Fuente: /).count()) < 4) throw new Error('Faltan los chips de fuente')
  await capturar('completa')
}

// El vestuario con la final ya jugada: el Analista ha explicado solo el último gol, con
// el sello del Crítico y sus fuentes; luego se pide con «¿Por qué?» una alerta que el
// Crítico rechaza (el mock rechaza los cambios de sistema) y se ve al Analista trabajando.
async function vestuario(pagina, capturar) {
  // En móvil el vestuario es una pestaña.
  const pestana = pagina.getByRole('tablist', { name: 'Secciones' }).getByRole('tab', { name: 'Vestuario' })
  if (await pestana.isVisible()) await pestana.click()

  const feed = pagina.locator('ol[aria-live="polite"]')
  const alertas = feed.locator('li')
  if ((await alertas.count()) < 10) throw new Error('El vestuario no tiene las alertas de la final')
  if ((await feed.locator('li[class*="activa"]').count()) !== 1) {
    throw new Error('Debe haber una sola alerta activa')
  }
  const porque = (alerta) => alerta.getByRole('button', { name: /^¿Por qué\?/ })

  // El Analista explica solo las alertas: el gol de España en el 86' llega explicado.
  const ultima = alertas.filter({ hasText: 'Gol de España: ' }).first()
  await ultima.getByText('lo ha explicado sin que se lo pidas').waitFor()
  await ultima.getByText('Revisado: verificado').waitFor()
  if ((await ultima.locator('details').count()) < 1) throw new Error('Faltan los chips de fuente')
  if (await porque(ultima).count()) throw new Error('Una alerta ya explicada no debe ofrecer «¿Por qué?»')
  await ultima.scrollIntoViewIfNeeded()
  await capturar('vestuario-solo')

  // `amenaza_sostenida` (ADR 0008): su texto sale de `datos` del Observador.
  const amenaza = alertas.filter({ hasText: 'lleva 5 minutos amenazando: 0,34 de xT en 24 acciones' }).first()
  await amenaza.waitFor()
  await amenaza.scrollIntoViewIfNeeded()
  await capturar('vestuario-amenaza', true) // página entera: en móvil el feed no tiene scroll propio

  // Las que el Crítico rechaza no se ofrecen solas: se piden con «¿Por qué?».
  const cambio = alertas.filter({ hasText: 'cambia de sistema' }).first()
  await porque(cambio).click()
  await pagina.getByRole('img', { name: 'Analista, trabajando' }).waitFor()
  await cambio.scrollIntoViewIfNeeded()
  await capturar('vestuario-trabajando')
  await cambio.getByText('Revisado: sin verificar').waitFor()
  await cambio.scrollIntoViewIfNeeded()
  await capturar('vestuario-sello')

  await momentum(pagina, capturar, pestana)
  await caraACara(pagina, capturar)
  await pregunta(pagina, capturar)
}

const abrirPestana = async (pagina, nombre) => {
  const pestana = pagina.getByRole('tablist', { name: 'Secciones' }).getByRole('tab', { name: nombre })
  if (await pestana.isVisible()) await pestana.click()
}

// El momentum pinta los 6 tramos y, al pulsar una marca de alerta, el replay salta a ese minuto.
async function momentum(pagina, capturar) {
  await abrirPestana(pagina, 'Directo')
  // El paso anterior deja elegida la capa Amenaza (de Inglaterra): se vuelve a la capa por
  // defecto para que esta captura y la de la pregunta salgan como las ve quien abre el partido.
  const jugadas = pagina.getByRole('button', { name: 'Jugadas', exact: true })
  if (await jugadas.isVisible()) await jugadas.click()
  const grafico = pagina.getByRole('group', { name: 'Dominio territorial por tramo' })
  const tramos = grafico.locator('text', { hasText: /^\d+-\d+\+?'$/ })
  if ((await tramos.count()) !== 6) throw new Error('El momentum no pinta los 6 tramos')
  const marcas = grafico.getByRole('button', { name: /^Ir a la alerta/ })
  if ((await marcas.count()) < 10) throw new Error('El momentum no tiene las marcas de alerta')

  const reloj = () => pagina.locator('[aria-label="Ir a un minuto del partido"]').getAttribute('aria-valuetext')
  const antes = await reloj()
  await marcas.first().click()
  await pagina.waitForFunction(
    (previo) => document.querySelector('[aria-label="Ir a un minuto del partido"]').getAttribute('aria-valuetext') !== previo,
    antes,
  )
  await grafico.scrollIntoViewIfNeeded()
  await capturar('momentum', true)

  // La fuente del dominio, a un clic: el ⓘ abre la tabla y no se sale de la pantalla.
  const info = pagina.getByRole('group').filter({ has: pagina.getByLabel('Fuente: gold.metrica_tramo') }).first()
  await pagina.getByLabel('Fuente: gold.metrica_tramo').first().click()
  const burbuja = info.getByText('gold.metrica_tramo', { exact: true })
  await burbuja.waitFor()
  const caja = await burbuja.boundingBox()
  const ancho = pagina.viewportSize().width
  if (!caja || caja.x < 0 || caja.x + caja.width > ancho) throw new Error('La burbuja de la fuente se sale')
  await capturar('fuente-abierta', true)
  await pagina.getByLabel('Fuente: gold.metrica_tramo').first().click()
  const resumen = pagina.getByText(/^Fuentes de los datos de esta vista/)
  if (!(await resumen.count())) throw new Error('Faltan las fuentes de la vista, al pie')
  // Plegadas por defecto: discretas; se despliegan al pulsar.
  if (await pagina.getByText('Cada cifra sale de una tabla de Gold').isVisible()) {
    throw new Error('Las fuentes de la vista tienen que salir plegadas')
  }
  await resumen.click()
  await pagina.getByText('Cada cifra sale de una tabla de Gold').waitFor()
  await capturar('fuentes-desplegadas', true)
  await resumen.click()
}

// T2004 · La franja «Dato del torneo» de Inicio: cuatro datos con su ⓘ, que se pausan y se eligen con los puntos.
async function datoTorneo(pagina, pantalla, fallos, destino) {
  const donde = `inicio-dato-torneo ${pantalla}`
  try {
    const franja = pagina.locator('[data-dato-torneo]')
    await franja.waitFor({ timeout: 5000 })
    const puntos = franja.getByRole('button', { name: /^Ver: / })
    if ((await puntos.count()) !== 4) fallos.push(`${donde}: no hay cuatro datos`)
    if ((await franja.getByLabel(/^Fuente: /).count()) !== 1) fallos.push(`${donde}: falta el ⓘ de la fuente`)
    const pausa = franja.getByRole('button', { name: 'Pausar la rotación de datos' })
    await pausa.click()
    if (!(await franja.getByRole('button', { name: 'Reanudar la rotación de datos' }).count())) {
      fallos.push(`${donde}: no se puede pausar`)
    }
    const vistos = new Set()
    for (let i = 0; i < 4; i++) {
      await puntos.nth(i).click()
      vistos.add(await franja.locator('a').first().textContent())
    }
    if (vistos.size !== 4) fallos.push(`${donde}: los cuatro datos no son distintos`)
    await puntos.nth(0).click()
    await franja.scrollIntoViewIfNeeded()
    await franja.screenshot({ path: `${destino}inicio-dato-torneo-${pantalla}.png` })
    // Pausada, no cambia sola: pasados 6,5 s sigue el mismo dato.
    if (pantalla === 'escritorio') {
      const antes = await franja.locator('a').first().textContent()
      await pagina.waitForTimeout(6500)
      if ((await franja.locator('a').first().textContent()) !== antes) fallos.push(`${donde}: rota estando en pausa`)
    }
  } catch (error) {
    fallos.push(`${donde}: ${error.message}`)
  }
}

// El cara a cara con las cinco filas.
async function caraACara(pagina, capturar) {
  await abrirPestana(pagina, 'Datos')
  const filas = pagina.locator('section', { has: pagina.getByRole('heading', { name: /^Cara a cara/ }) }).getByRole('img')
  if ((await filas.count()) !== 5) throw new Error('El cara a cara no tiene sus cinco filas')
  await capturar('cara-a-cara', true)

  // «Quién generó más peligro»: 5 jugadores por selección, cada uno con enlace a su página.
  const peligro = pagina.locator('section', { has: pagina.getByRole('heading', { name: 'Quién generó más peligro' }) })
  await peligro.getByRole('link', { name: /Ver su página$/ }).first().waitFor({ timeout: 5000 })
  if ((await peligro.getByRole('link', { name: /Ver su página$/ }).count()) !== 10) {
    throw new Error('El ranking de xT no tiene 5 jugadores por selección')
  }
  await peligro.scrollIntoViewIfNeeded()
  await capturar('jugadores-xt', true)

}

// El chat: una propuesta, la camiseta del Analista trabajando y la respuesta con sello y fuentes.
async function pregunta(pagina, capturar) {
  await abrirPestana(pagina, 'Pregunta')
  await pagina.getByRole('button', { name: '¿Cómo presionó cada selección?' }).click()
  await pagina.getByRole('img', { name: 'Analista, trabajando' }).waitFor()
  // Mientras trabaja, cuenta qué consulta y cuándo revisa el Crítico.
  await pagina.getByText('Consulta el dominio por tramos').waitFor()
  // El paso del Crítico dura medio segundo: se empieza a esperar antes de la captura, que tarda.
  const critico = pagina.getByText('El Crítico comprueba cada cifra').waitFor()
  await capturar('pregunta-trabajando', true)
  await critico
  // En el chat: el vestuario también tiene sellos (las alertas que el Analista explicó solo).
  const chat = pagina.getByLabel('Conversación')
  await chat.getByText('Revisado: verificado').waitFor()
  if ((await chat.locator('details').count()) < 1) throw new Error('La respuesta no trae sus fuentes')
  await capturar('pregunta', true)

  // T2001: «Compartir» genera la imagen vertical de 1080 × 1350 (en el navegador de pruebas no hay
  // `navigator.share` con ficheros: se descarga). Se guarda como `compartir-respuesta`.
  const compartir = chat.getByRole('button', { name: 'Compartir' })
  if ((await compartir.count()) !== 1) throw new Error('Una respuesta verificada debe ofrecer «Compartir»')
  const [descarga] = await Promise.all([pagina.waitForEvent('download', { timeout: 15_000 }), compartir.click()])
  const ancho = pagina.viewportSize().width
  const ruta = `${destino}compartir-respuesta-${ancho}.png`
  await descarga.saveAs(ruta)
  const cabecera = await readFile(ruta)
  const [w, h] = [cabecera.readUInt32BE(16), cabecera.readUInt32BE(20)]
  if (w !== 1080 || h !== 1350) throw new Error(`La imagen para compartir mide ${w} × ${h}, no 1080 × 1350`)
}

// «Cómo funciona» (T1101): lo que debe verse cuando las animaciones han terminado: 4 diagramas con
// todas sus cajas, flechas trazadas, las tres camisetas y el sello «Revisado: verificado».
const TODO_VISIBLE = () => {
  const faltan = []
  const diagramas = document.querySelectorAll('svg[data-nodos]')
  if (diagramas.length !== 4) faltan.push(`hay ${diagramas.length} diagramas, no 4`)
  for (const caja of document.querySelectorAll('svg[data-nodos] g[class*="nodo"]')) {
    if (getComputedStyle(caja).opacity !== '1') faltan.push('una caja no es visible')
  }
  for (const flecha of document.querySelectorAll('svg[data-nodos] path[class*="flecha"]')) {
    if (parseFloat(getComputedStyle(flecha).strokeDashoffset) !== 0) faltan.push('una flecha no está trazada')
  }
  const agentes = document.querySelectorAll('li[class*="agente"]')
  if (agentes.length !== 3) faltan.push(`hay ${agentes.length} agentes, no 3`)
  for (const agente of agentes) {
    if (getComputedStyle(agente).opacity !== '1') faltan.push('un agente no es visible')
  }
  if (document.querySelector('[data-paso]')?.getAttribute('data-paso') !== '4') faltan.push('la pregunta no llega al sello')
  if (!document.body.textContent.includes('Revisado: verificado')) faltan.push('falta el sello')
  const enlaces = [...document.querySelectorAll('a[href*="/docs/adr/"]')].map((a) => a.getAttribute('href').match(/\/(\d{4})-/)[1])
  if (enlaces.join() !== '0001,0002,0006,0003,0004,0004,0005,0007') faltan.push(`enlaces a ADR: ${enlaces.join()}`)
  return [...new Set(faltan)]
}

// Recorre los cuatro bloques para que se dibujen y espera al sello del bucle.
async function comoFunciona(pagina, fallos) {
  const donde = `como-funciona ${pagina.viewportSize().width} px`
  for (const bloque of await pagina.locator('section[data-bloque]').all()) {
    await bloque.scrollIntoViewIfNeeded()
    await pagina.waitForTimeout(300)
  }
  await pagina.locator('[data-paso="4"]').waitFor({ timeout: 15_000 })
  // Las flechas escalonadas del último bloque (4 cajas × 0,55 s + trazo).
  await pagina.waitForTimeout(3000)
  for (const falta of await pagina.evaluate(TODO_VISIBLE)) fallos.push(`${donde}: ${falta}`)
  await pagina.evaluate(() => window.scrollTo(0, 0))
}

// «Mi partido» (T1302): ficheros elegidos, procesando, error, listo y el diálogo de borrar.
// Los ficheros son pequeños y salen de la memoria; el servidor de mentira (mocks) simula la
// subida y, con las marcas de sessionStorage, no acaba nunca (`carga-lenta`) o la rechaza
// con el motivo del servidor (`falla-una-vez`).
async function miPartido(pagina, fallos, capturar) {
  const donde = `mi-partido ${pagina.viewportSize().width} px`
  const evento = { id: 'a1', type: { id: 30, name: 'Pass' }, period: 1, minute: 0, team: { id: 1, name: 'Spain' } }
  const seleccion = { team_id: 1, team_name: 'Spain', lineup: [] }
  const fichero = (contenido) => ({
    name: '3943043.json',
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify(contenido)),
  })
  const marca = (clave, valor) =>
    pagina.evaluate(([c, v]) => (v ? sessionStorage.setItem(c, v) : sessionStorage.removeItem(c)), [clave, valor])
  const rellenar = async () => {
    await pagina.locator('[data-entrada="Eventos"]').setInputFiles(fichero([evento]))
    await pagina.locator('[data-entrada="Alineaciones"]').setInputFiles(fichero([seleccion]))
    await pagina.getByLabel('Local').fill('Spain')
    await pagina.getByLabel('Visitante').fill('England')
    await pagina.getByLabel('Fecha').fill('2024-07-14')
    await pagina.getByLabel('Competición').fill('Euro 2024')
  }
  const subir = pagina.getByRole('button', { name: 'Subir y analizar' })
  try {
    // T1402: el selector de formato cambia los ficheros que hacen falta (capturas `mi-partido-wyscout-*`).
    await pagina.getByLabel('Wyscout').check()
    await pagina.locator('[data-zona="Jugadores"]').waitFor({ timeout: 5000 })
    if ((await pagina.locator('[data-entrada]').count()) !== 3) fallos.push(`${donde}: Wyscout no pide tres ficheros`)
    await capturar('wyscout-formato')
    await pagina.locator('[data-entrada="Eventos"]').setInputFiles(
      fichero([{ eventName: 'Pass', teamId: 1, matchPeriod: '1H' }]),
    )
    await pagina.locator('[data-entrada="Partido"]').setInputFiles(fichero({ teamsData: {} }))
    await pagina.locator('[data-entrada="Jugadores"]').setInputFiles(fichero([{ wyId: 1 }]))
    await pagina.getByLabel('Local').fill('Spain')
    await pagina.getByLabel('Visitante').fill('England')
    // T2102: el servidor comprueba los ficheros y la lista de ✓ y ✗ sale antes del botón.
    await pagina.getByText('Esto es lo que se podrá analizar').waitFor({ timeout: 5000 })
    if (!(await pagina.getByText('(sin xG)').count())) fallos.push(`${donde}: la comprobación no dice «sin xG»`)
    if ((await pagina.locator('[data-calculable="true"]').count()) < 1) fallos.push(`${donde}: la comprobación no marca ninguna métrica ✓`)
    if (await subir.isDisabled()) fallos.push(`${donde}: con los ficheros de Wyscout no deja subir`)
    await capturar('wyscout-ficheros')
    await capturar('comprobacion')
    await pagina.getByLabel('StatsBomb').check()
    if ((await pagina.locator('[data-entrada="Alineaciones"]').count()) !== 1) fallos.push(`${donde}: StatsBomb no pide alineaciones`)
    if (!(await subir.isDisabled())) fallos.push(`${donde}: al cambiar de formato siguen los ficheros anteriores`)

    // Sin ficheros ni nombres no se puede subir.
    if (!(await subir.isDisabled())) fallos.push(`${donde}: se puede subir sin ficheros`)
    await rellenar()
    await pagina.waitForTimeout(200)
    if (await subir.isDisabled()) fallos.push(`${donde}: con ficheros y nombres no deja subir`)
    await capturar('ficheros')

    // Un fichero que no es de StatsBomb avisa y no deja subir (T2102).
    await pagina
      .locator('[data-entrada="Eventos"]')
      .setInputFiles({ name: 'malo.json', mimeType: 'application/json', buffer: Buffer.from('[{"x":1}]') })
    await pagina.getByText('le falta el campo «id»').waitFor({ timeout: 5000 })
    if (!(await subir.isDisabled())) fallos.push(`${donde}: con un fichero inválido deja subir`)
    await capturar('aviso')
    await rellenar()

    // Procesando: los cuatro pasos, con el actual marcado.
    await marca('pizarra:carga-lenta', 'subida')
    await subir.click()
    await pagina.getByText('Los pasos son orientativos').waitFor({ timeout: 5000 })
    await pagina.waitForTimeout(1300)
    if ((await pagina.locator('[aria-current="step"]').count()) !== 1) fallos.push(`${donde}: no marca el paso actual`)
    await capturar('procesando')

    // Error: el motivo del servidor y qué hacer.
    await marca('pizarra:carga-lenta', null)
    await marca('pizarra:falla-una-vez', 'subida')
    await pagina.goto(`${pagina.url().split('/mi-partido')[0]}/mi-partido`, { waitUntil: 'networkidle' })
    await rellenar()
    await subir.click()
    const alerta = pagina.getByRole('alert').filter({ hasText: 'No se ha podido subir' })
    await alerta.waitFor({ timeout: 8000 })
    if (!(await alerta.textContent()).includes('falta el campo «period»')) fallos.push(`${donde}: el error no dice el motivo`)
    await capturar('error')

    // Listo: «Abrir mi partido» y el partido en la lista de subidos.
    await marca('pizarra:falla-una-vez', null)
    await pagina.getByRole('button', { name: 'Volver a intentarlo' }).click()
    await subir.click()
    const abrir = pagina.getByRole('link', { name: 'Abrir mi partido' })
    await abrir.waitFor({ timeout: 10_000 })
    await pagina.waitForTimeout(300)
    await capturar('listo')

    // Borrar pide confirmación con un diálogo propio; cancelar no borra.
    await pagina.getByRole('button', { name: /^Borrar/ }).first().click()
    const dialogo = pagina.getByRole('dialog', { name: '¿Borrar este partido?' })
    await dialogo.waitFor({ timeout: 5000 })
    await capturar('borrar')
    await dialogo.getByRole('button', { name: 'Cancelar' }).click()
    await dialogo.waitFor({ state: 'hidden', timeout: 5000 })
    if ((await pagina.getByRole('button', { name: /^Borrar/ }).count()) < 1) fallos.push(`${donde}: cancelar borró el partido`)
    await pagina.getByRole('button', { name: /^Borrar/ }).first().click()
    await dialogo.getByRole('button', { name: 'Sí, borrar' }).click()
    await pagina.getByText('Aún no has subido ningún partido').waitFor({ timeout: 5000 })
  } catch (error) {
    fallos.push(`${donde}: ${error.message}`)
  } finally {
    await marca('pizarra:carga-lenta', null).catch(() => {})
    await marca('pizarra:falla-una-vez', null).catch(() => {})
  }
}

// Con `prefers-reduced-motion` todo aparece quieto y en su estado final, sin bucle y sin scroll.
async function comoFuncionaSinMovimiento(navegador, base, fallos) {
  const pagina = await navegador.newPage({ viewport: PANTALLAS.movil, reducedMotion: 'reduce' })
  try {
    await pagina.goto(`${base}/como-funciona`, { waitUntil: 'networkidle' })
    await pagina.locator('[data-paso="4"]').waitFor({ timeout: 5000 })
    for (const falta of await pagina.evaluate(TODO_VISIBLE)) fallos.push(`como-funciona sin movimiento: ${falta}`)
    // Sin bucle: pasado más de un paso del bucle normal, sigue en el sello.
    await pagina.waitForTimeout(1800)
    if ((await pagina.locator('[data-paso="4"]').count()) !== 1) fallos.push('como-funciona sin movimiento: el bucle sigue')
    const sobra = await pagina.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    if (sobra > 0) fallos.push(`como-funciona sin movimiento: ${sobra}px de scroll horizontal`)
  } catch (error) {
    fallos.push(`como-funciona sin movimiento: ${error.message}`)
  }
  await pagina.close()
}

// Pantalla de selección: vacío (una selección sin datos de ejemplo), carga y error con reintento.
async function estadosSeleccion(pagina, base, fallos) {
  const destinoPng = (nombre) => `${destino}${nombre}-escritorio.png`
  const ruta = '/seleccion/Italy'

  await pagina.goto(base + ruta, { waitUntil: 'networkidle' })
  try {
    await pagina.getByText('Aún no hay estilos de juego calculados').waitFor({ timeout: 5000 })
    await pagina.getByText('Esta selección todavía no tiene informe.').waitFor({ timeout: 5000 })
    await pagina.screenshot({ path: destinoPng('seleccion-vacio') })
    for (const problema of await comprobarAccesibilidad(pagina)) fallos.push(`seleccion-vacio: ${problema}`)
  } catch {
    fallos.push('La selección sin datos no muestra el estado vacío')
  }

  await pagina.evaluate(() => sessionStorage.setItem('pizarra:carga-lenta', 'seleccion'))
  await pagina.goto(base + RUTAS.seleccion, { waitUntil: 'domcontentloaded' })
  try {
    await pagina.getByRole('status').first().waitFor({ timeout: 5000 })
    await pagina.screenshot({ path: destinoPng('seleccion-carga') })
  } catch {
    fallos.push('La selección no muestra el estado de carga')
  }
  await pagina.evaluate(() => sessionStorage.removeItem('pizarra:carga-lenta'))

  await pagina.addInitScript(() => sessionStorage.setItem('pizarra:falla-una-vez', 'seleccion'))
  await pagina.goto(base + RUTAS.seleccion, { waitUntil: 'networkidle' })
  const reintentos = pagina.getByRole('alert').getByRole('button', { name: 'Reintentar' })
  try {
    await reintentos.first().waitFor({ timeout: 5000 })
    await pagina.screenshot({ path: destinoPng('seleccion-error') })
    await pagina.evaluate(() => sessionStorage.removeItem('pizarra:falla-una-vez'))
    while ((await reintentos.count()) > 0) await reintentos.first().click()
    await pagina.getByText('Presiona mucho').waitFor({ timeout: 5000 })
    await pagina.getByRole('alert').waitFor({ state: 'detached', timeout: 5000 })
  } catch {
    fallos.push('Reintentar no vuelve a pedir los datos de la selección')
  }
}

// Preparar rival: sin elegir, rival sin datos (vacío), carga y error con reintento.
async function estadosRival(pagina, base, fallos) {
  const destinoPng = (nombre) => `${destino}${nombre}-escritorio.png`

  await pagina.goto(base + '/rival', { waitUntil: 'networkidle' })
  try {
    await pagina.getByText('Elige tu selección y el rival').waitFor({ timeout: 5000 })
    await pagina.screenshot({ path: destinoPng('rival-sin-elegir') })
  } catch {
    fallos.push('Preparar rival sin elegir no muestra el estado vacío')
  }

  await pagina.goto(base + '/rival?propia=Spain&rival=Italy', { waitUntil: 'networkidle' })
  try {
    await pagina.getByText('Todavía no hay ficha para preparar este rival.').waitFor({ timeout: 5000 })
    await pagina.getByText('Aún no hay estilos de juego calculados').waitFor({ timeout: 5000 })
    await pagina.screenshot({ path: destinoPng('rival-vacio') })
    for (const problema of await comprobarAccesibilidad(pagina)) fallos.push(`rival-vacio: ${problema}`)
  } catch {
    fallos.push('Preparar rival sin datos no muestra el estado vacío')
  }

  await pagina.evaluate(() => sessionStorage.setItem('pizarra:carga-lenta', 'seleccion'))
  await pagina.goto(base + RUTAS.preparar, { waitUntil: 'domcontentloaded' })
  try {
    await pagina.getByRole('status').first().waitFor({ timeout: 5000 })
    await pagina.screenshot({ path: destinoPng('rival-carga') })
  } catch {
    fallos.push('Preparar rival no muestra el estado de carga')
  }
  await pagina.evaluate(() => sessionStorage.removeItem('pizarra:carga-lenta'))

  // El script de inicio del informe pone su propia marca en cada navegación: este, que
  // va después, pisa la marca solo en `/rival` y no afecta al resto de pantallas.
  await pagina.addInitScript(() => {
    if (location.pathname === '/rival') sessionStorage.setItem('pizarra:falla-una-vez', 'seleccion')
  })
  await pagina.goto(base + RUTAS.preparar, { waitUntil: 'networkidle' })
  const reintentos = pagina.getByRole('alert').getByRole('button', { name: 'Reintentar' })
  try {
    await reintentos.first().waitFor({ timeout: 5000 })
    await pagina.screenshot({ path: destinoPng('rival-error') })
    await pagina.evaluate(() => sessionStorage.removeItem('pizarra:falla-una-vez'))
    while ((await reintentos.count()) > 0) await reintentos.first().click()
    await pagina.getByText('Presionar alto en la salida de balón').waitFor({ timeout: 5000 })
    await pagina.getByRole('alert').waitFor({ state: 'detached', timeout: 5000 })
  } catch (error) {
    fallos.push(`Reintentar no vuelve a pedir los datos de Preparar rival: ${error.message}`)
  }
}

// T1102: el informe en tarjetas. Comprueba la descarga del Markdown, los enlaces al replay y la
// vista de impresión (sin controles y en dos hojas A4 como máximo), y la fotografía.
async function informeVisual(pagina, base, destino, fallos) {
  await pagina.goto(base + RUTAS.informe, { waitUntil: 'networkidle' })
  await pagina.getByRole('heading', { name: 'Momentos clave' }).waitFor({ timeout: 5000 })
  await pagina.evaluate(() => document.fonts.ready)

  const enlaces = pagina.getByRole('link', { name: /^Ver en el replay/ })
  const total = await enlaces.count()
  if (total === 0) fallos.push('El informe no tiene momentos con enlace al replay')
  else {
    const href = (await enlaces.first().getAttribute('href')) ?? ''
    if (!/\/partido\/3943043\?minuto=\d+(&periodo=[1-4])?$/.test(href)) fallos.push(`Enlace al replay del informe: «${href}»`)
  }
  if ((await pagina.getByRole('group', { name: /^Jugadores de / }).count()) !== 2) {
    fallos.push('El informe no muestra los jugadores de las dos selecciones')
  }

  try {
    const [descarga] = await Promise.all([
      pagina.waitForEvent('download', { timeout: 5000 }),
      pagina.getByRole('button', { name: 'Descargar Markdown' }).click(),
    ])
    const ruta = await descarga.path()
    const texto = await readFile(ruta, 'utf8')
    if (!descarga.suggestedFilename().endsWith('.md') || !texto.startsWith('# Informe')) {
      fallos.push(`La descarga del informe no es el Markdown: ${descarga.suggestedFilename()}`)
    }
  } catch (error) {
    fallos.push(`El botón «Descargar Markdown» no descarga: ${error.message}`)
  }

  // Impresión: una hoja A4 son 794 × 1123 px a 96 ppp.
  await pagina.setViewportSize({ width: 794, height: 1123 })
  await pagina.emulateMedia({ media: 'print' })
  await pagina.waitForTimeout(300)
  await pagina.screenshot({ path: `${destino}informe-impresion-escritorio.png`, fullPage: true })
  if (await pagina.getByRole('button', { name: 'Descargar Markdown' }).isVisible()) {
    fallos.push('La vista de impresión del informe enseña los controles')
  }
  const fondo = await pagina.evaluate(() => getComputedStyle(document.body).backgroundColor)
  if (fondo !== 'rgb(255, 255, 255)') fallos.push(`La impresión del informe no tiene fondo blanco: ${fondo}`)
  const pdf = await pagina.pdf({ format: 'A4', printBackground: true })
  const hojas = (pdf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) ?? []).length
  console.log(`Informe impreso: ${hojas} hojas A4`)
  if (hojas < 1 || hojas > 2) fallos.push(`El informe impreso ocupa ${hojas} hojas A4 (máximo 2)`)
  await pagina.emulateMedia({ media: null })
  await pagina.setViewportSize(PANTALLAS.escritorio)
}

// Con `npm run captura -- --entero` (unos 4 minutos más) la final se reproduce además
// entera a ×30, en tiempo real, mirando cada fotograma: sin parones ni saltos de reloj.
async function entero(pagina) {
  await pagina.getByRole('button', { name: 'Reproducir', exact: true }).click()
  const medida = await pagina.evaluate(
    () =>
      new Promise((resolver) => {
        const inicio = performance.now()
        let anterior = inicio
        let antes = ''
        const m = { segundos: 0, mayorParon: 0, mayorEspera: 0, saltos: [], marcador: '' }
        let cambio = inicio
        const minutos = (texto) => texto.split('+').reduce((suma, n) => suma + parseInt(n, 10), 0)
        requestAnimationFrame(function mirar(ahora) {
          m.mayorParon = Math.max(m.mayorParon, ahora - anterior)
          anterior = ahora
          const reloj = document.querySelector('[aria-label="Ir a un minuto del partido"]').getAttribute('aria-valuetext')
          if (reloj !== antes && reloj !== 'Sin empezar') {
            // Solo se puede volver atrás del añadido de la primera parte al 46'.
            const paso = antes ? minutos(reloj) - minutos(antes) : 0
            if (paso > 1 || (paso < 0 && !antes.startsWith('45+'))) m.saltos.push([antes, reloj])
            if (antes) m.mayorEspera = Math.max(m.mayorEspera, ahora - cambio)
            antes = reloj
            cambio = ahora
          }
          if (document.querySelector('button[aria-label=Repetir]')) {
            m.segundos = (ahora - inicio) / 1000
            m.marcador = document.querySelector('h1').textContent
            resolver(m)
          } else requestAnimationFrame(mirar)
        })
      }),
  )
  console.log('Reproducción entera:', JSON.stringify(medida))
  if (medida.saltos.length || medida.marcador !== 'España 2, Inglaterra 1') {
    throw new Error('La reproducción entera tiene saltos o no acaba 2-1')
  }
}

// ---- Comprobaciones de accesibilidad (sin axe-core) ----

const hexARgb = (hex) => {
  const h = hex.replace('#', '')
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16))
}
const mezclar = (frente, fondo, alfa) => frente.map((c, i) => c * alfa + fondo[i] * (1 - alfa))
const luminancia = (rgb) => {
  const [r, g, b] = rgb.map((c) => {
    const s = c / 255
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
// Contraste WCAG entre dos colores [r, g, b]: de 1 a 21.
export function contraste(a, b) {
  const [clara, oscura] = [luminancia(a), luminancia(b)].sort((x, y) => y - x)
  return (clara + 0.05) / (oscura + 0.05)
}

// Pares (texto, fondo) que usa la interfaz para texto, leídos de tokens.css.
// Los dos últimos son las etiquetas del sello (color fijo sobre un 20 % / 15 % del token).
async function comprobarContrastes() {
  const css = await readFile(new URL('../src/estilos/tokens.css', import.meta.url), 'utf8')
  const t = {}
  for (const [, nombre, valor] of css.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})/g)) t[nombre] = hexARgb(valor)
  const fondos = ['estadio', 'grada', 'grada-alta']
  const pares = []
  for (const texto of ['cal', 'cal-tenue', 'amarilla', 'roja-texto']) {
    for (const fondo of fondos) pares.push([`--${texto} sobre --${fondo}`, t[texto], t[fondo]])
  }
  pares.push(['--estadio sobre --amarilla', t.estadio, t.amarilla])
  pares.push(['#7dd3a0 sobre --cesped 20 % (sello verificado)', hexARgb('#7dd3a0'), mezclar(t.cesped, t.grada, 0.2)])
  pares.push(['#ff8a8e sobre --roja 15 % (sello sin verificar)', hexARgb('#ff8a8e'), mezclar(t.roja, t.grada, 0.15)])
  const malos = []
  for (const [nombre, texto, fondo] of pares) {
    const c = contraste(texto, fondo)
    if (c < 4.5) malos.push(`Contraste ${c.toFixed(2)}:1 (< 4,5:1) en ${nombre}`)
  }
  return malos
}

// T904 · Cargas y errores con forma de las páginas y zonas que aún no tenían captura.
// `recurso` es la marca de prueba del mock (`pizarra:carga-lenta` / `pizarra:falla-una-vez`);
// `forma` es el esqueleto que debe verse al cargar (`data-forma` de `Hueco`).
const ESTADOS = [
  { nombre: 'inicio', ruta: '/', recurso: 'partidos', forma: 'tarjetas', pantallas: ['escritorio', 'movil'] },
  { nombre: 'partido', ruta: RUTAS.partido, recurso: 'partido', forma: 'campo', pantallas: ['escritorio', 'movil'] },
  { nombre: 'partido-momentum', ruta: RUTAS.partido, recurso: 'metricas', forma: 'barras', pantallas: ['escritorio', 'movil'] },
  { nombre: 'partido-caraacara', ruta: RUTAS.partido, recurso: 'metricas', forma: 'filas', datos: true, pantallas: ['escritorio'] },
  { nombre: 'partido-jugadores', ruta: RUTAS.partido, recurso: 'xt-jugadores', forma: 'filas', datos: true, pantallas: ['escritorio'] },
  { nombre: 'campo-red', ruta: RUTAS.partido, recurso: 'red-pases', forma: 'campo', capa: 'Red de pases', pantallas: ['escritorio'] },
  { nombre: 'campo-amenaza', ruta: RUTAS.partido, recurso: 'xt-zonas', forma: 'campo', capa: 'Amenaza', pantallas: ['escritorio'] },
  { nombre: 'jugador', ruta: RUTAS.jugador, recurso: 'jugador', forma: 'campo', pantallas: ['escritorio', 'movil'] },
  { nombre: 'torneo-ranking', ruta: RUTAS.torneo, recurso: 'torneo-ranking', forma: 'filas', datos: true, pantallas: ['escritorio', 'movil'] },
  { nombre: 'torneo-goleadores', ruta: RUTAS.torneo, recurso: 'torneo-goleadores', forma: 'filas', datos: true, pantallas: ['escritorio'] },
]

async function estadosConForma(navegador, base, fallos) {
  for (const estado of ESTADOS) {
    for (const pantalla of estado.pantallas) {
      const nombre = `${estado.nombre}-%-${pantalla}`
      const png = (momento) => `${destino}${nombre.replace('%', momento)}.png`
      // Una página nueva por estado: así las marcas de prueba no se arrastran a otros.
      const abrir = async (marca) => {
        const pagina = await navegador.newPage({ viewport: PANTALLAS[pantalla] })
        await pagina.addInitScript(([clave, recurso]) => sessionStorage.setItem(clave, recurso), [
          marca,
          estado.recurso,
        ])
        return pagina
      }
      const preparar = async (pagina, espera) => {
        await pagina.goto(base + estado.ruta, { waitUntil: espera })
        if (estado.capa) await pagina.getByRole('button', { name: estado.capa, exact: true }).click()
      }
      const sobra = (pagina) =>
        pagina.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)

      // Carga: el esqueleto con la forma de lo que viene, sin scroll horizontal.
      let pagina = await abrir('pizarra:carga-lenta')
      try {
        await preparar(pagina, 'domcontentloaded')
        const esqueleto = pagina.locator(`[role="status"][data-forma="${estado.forma}"]`).first()
        await esqueleto.waitFor({ state: 'visible', timeout: 8000 })
        await pagina.waitForTimeout(200)
        await pagina.screenshot({ path: png('carga'), fullPage: true })
        const ancho = await sobra(pagina)
        if (ancho > 0) fallos.push(`${estado.nombre}-carga ${pantalla}: ${ancho}px de scroll horizontal`)
        for (const problema of await comprobarAccesibilidad(pagina, { movil: pantalla === 'movil' })) {
          fallos.push(`${estado.nombre}-carga ${pantalla}: ${problema}`)
        }
      } catch {
        fallos.push(`${estado.nombre} ${pantalla}: no muestra el esqueleto «${estado.forma}» al cargar`)
      }
      await pagina.close()

      // Error: dice qué hacer, tiene «Reintentar» y al reintentar vuelve a pedir los datos.
      pagina = await abrir('pizarra:falla-una-vez')
      try {
        await preparar(pagina, 'networkidle')
        const alerta = pagina.getByRole('alert').filter({ has: pagina.getByRole('button', { name: 'Reintentar' }) })
        await alerta.first().waitFor({ state: 'visible', timeout: 8000 })
        if (!(await alerta.first().textContent())?.includes('vuelve a intentarlo')) {
          fallos.push(`${estado.nombre}-error ${pantalla}: el error no dice qué hacer`)
        }
        await pagina.screenshot({ path: png('error'), fullPage: true })
        const ancho = await sobra(pagina)
        if (ancho > 0) fallos.push(`${estado.nombre}-error ${pantalla}: ${ancho}px de scroll horizontal`)
        for (const problema of await comprobarAccesibilidad(pagina, { movil: pantalla === 'movil' })) {
          fallos.push(`${estado.nombre}-error ${pantalla}: ${problema}`)
        }
        await pagina.evaluate(() => sessionStorage.removeItem('pizarra:falla-una-vez'))
        await pagina.getByRole('alert').getByRole('button', { name: 'Reintentar' }).first().click()
        await pagina.getByRole('alert').filter({ has: pagina.getByRole('button', { name: 'Reintentar' }) }).waitFor({ state: 'detached', timeout: 8000 })
      } catch {
        fallos.push(`${estado.nombre} ${pantalla}: el error no muestra «Reintentar» o no se recupera`)
      }
      await pagina.close()
    }
  }
}

// Comprobaciones sobre la página ya cargada. Devuelve la lista de problemas con mensaje claro.
export async function comprobarAccesibilidad(pagina, { movil = false } = {}) {
  const problemas = await pagina.evaluate((movil) => {
    const salida = []
    const visible = (el) => {
      const r = el.getBoundingClientRect()
      const e = getComputedStyle(el)
      return r.width > 0 && r.height > 0 && e.visibility !== 'hidden' && e.display !== 'none'
    }
    const describir = (el) => {
      const clase = typeof el.className === 'string' && el.className ? `.${el.className.split(' ')[0]}` : ''
      return `<${el.tagName.toLowerCase()}${clase}> «${(el.textContent || '').trim().slice(0, 30)}»`
    }
    const nombreDe = (el) => {
      const ref = el.getAttribute('aria-labelledby')
      const porRef = ref ? ref.split(' ').map((id) => document.getElementById(id)?.textContent ?? '').join(' ') : ''
      return (
        el.getAttribute('aria-label') || porRef || el.getAttribute('title') || (el.textContent || '').trim() || ''
      ).trim()
    }
    for (const b of document.querySelectorAll('button, [role=button]')) {
      if (visible(b) && !nombreDe(b)) salida.push(`Botón sin nombre accesible: ${describir(b)}`)
    }
    for (const i of document.querySelectorAll('img, [role=img]')) {
      if (!visible(i) || i.getAttribute('aria-hidden') === 'true') continue
      const nombre = i.tagName === 'IMG' ? i.getAttribute('alt') ?? nombreDe(i) : nombreDe(i)
      if (!nombre && !(i.tagName === 'IMG' && i.getAttribute('alt') === '')) {
        salida.push(`Imagen sin nombre accesible: ${describir(i)}`)
      }
    }
    // Todo control enfocable lleva nombre accesible (botón, enlace, campo, [tabindex], rol interactivo).
    const ROLES = 'button, a[href], input:not([type=hidden]), select, textarea, summary, [tabindex], [role=button], [role=tab], [role=link], [role=slider], [role=checkbox], [role=switch]'
    for (const c of document.querySelectorAll(ROLES)) {
      if (!visible(c) || c.matches('[tabindex="-1"]:not(button, a, input, select, textarea, summary, [role=tab])')) continue
      if (c.tagName === 'INPUT' || c.tagName === 'SELECT' || c.tagName === 'TEXTAREA') {
        const etiqueta = c.labels?.length ? [...c.labels].map((l) => l.textContent).join('').trim() : ''
        if (!nombreDe(c) && !etiqueta && !c.getAttribute('placeholder')) {
          salida.push(`Campo sin nombre accesible: ${describir(c)}`)
        }
      } else if (!nombreDe(c)) {
        salida.push(`Control enfocable sin nombre accesible: ${describir(c)}`)
      }
    }
    // SVG informativo (sin aria-hidden ni role=presentation) con nombre, o escondido.
    for (const s of document.querySelectorAll('svg')) {
      if (!visible(s) || s.closest('[aria-hidden=true]') || s.parentElement?.closest('svg')) continue
      const rol = s.getAttribute('role')
      if (rol === 'presentation' || rol === 'none') continue
      const informativo = rol === 'img' || rol === 'group' || s.hasAttribute('aria-label') || s.hasAttribute('aria-labelledby')
      const conTexto = s.querySelector('title') || (s.textContent || '').trim()
      if (!informativo && !conTexto) salida.push(`SVG sin aria-hidden ni nombre: ${describir(s)}`)
      else if (informativo && !nombreDe(s) && !s.querySelector(':scope > title')) {
        salida.push(`SVG informativo sin nombre accesible: ${describir(s)}`)
      }
    }
    // Contraste AA con colores computados sobre el fondo opaco más cercano (los degradados e
    // imágenes se miden contra el color de fondo sólido que tienen debajo: aproximado).
    const analizar = (texto) => {
      const m = texto.match(/rgba?\(([^)]+)\)/)
      if (!m) return null
      const [r, g, b, a = 1] = m[1].split(/[ ,/]+/).filter(Boolean).map(Number)
      return [r, g, b, a]
    }
    const lum = ([r, g, b]) => {
      const [x, y, z] = [r, g, b].map((c) => {
        const s = c / 255
        return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * x + 0.7152 * y + 0.0722 * z
    }
    const fondoDe = (el) => {
      const capas = []
      for (let n = el; n; n = n.parentElement) {
        const c = analizar(getComputedStyle(n).backgroundColor)
        if (c && c[3] > 0) capas.push(c)
        if (c && c[3] >= 1) break
      }
      let base = analizar(getComputedStyle(document.body).backgroundColor)
      if (!base || base[3] < 1) base = [10, 20, 32, 1]
      let rgb = capas.length && capas[capas.length - 1][3] >= 1 ? capas.pop().slice(0, 3) : base.slice(0, 3)
      while (capas.length) {
        const c = capas.pop()
        rgb = rgb.map((v, i) => c[i] * c[3] + v * (1 - c[3]))
      }
      return rgb
    }
    const opacidad = (el) => {
      let o = 1
      for (let n = el; n; n = n.parentElement) o *= Number(getComputedStyle(n).opacity)
      return o
    }
    for (const el of document.querySelectorAll('body *')) {
      if (!visible(el) || el.closest('svg') && el.tagName !== 'text' && el.tagName !== 'tspan') continue
      if (el.closest('[aria-hidden=true]')) continue
      const propio = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())
      if (!propio) continue
      const e = getComputedStyle(el)
      if (el.closest('[aria-disabled=true], :disabled')) continue
      const c = analizar(el.tagName === 'text' || el.tagName === 'tspan' ? e.fill : e.color)
      if (!c) continue
      // El rótulo de una camiseta va sobre su tela (un trazo del SVG), no sobre el fondo de la página.
      const tela = el.closest('svg')?.querySelector('[class*=tela]')
      const telaRgb = tela && analizar(getComputedStyle(tela).fill)
      const fondo = telaRgb ? telaRgb.slice(0, 3) : fondoDe(el)
      const o = opacidad(el) * c[3]
      const texto = c.slice(0, 3).map((v, i) => v * o + fondo[i] * (1 - o))
      const [claro, oscuro] = [lum(texto), lum(fondo)].sort((x, y) => y - x)
      const ratio = (claro + 0.05) / (oscuro + 0.05)
      const px = parseFloat(e.fontSize)
      const grande = px >= 24 || (px >= 18.66 && Number(e.fontWeight) >= 700)
      if (ratio < (grande ? 3 : 4.5)) {
        salida.push(`Contraste ${ratio.toFixed(2)}:1 (< ${grande ? 3 : 4.5}:1) en ${describir(el)}`)
      }
    }
    // Vestuario: la lista de alertas es una región viva educada.
    const vestuario = document.querySelector('aside[aria-label=Vestuario]')
    if (vestuario && visible(vestuario)) {
      const vivo = vestuario.querySelector('ol[aria-live=polite]')
      if (!vivo) salida.push('El Vestuario no tiene aria-live="polite"')
      else if (vivo.getAttribute('aria-relevant') !== 'additions') salida.push('El Vestuario no tiene aria-relevant="additions"')
    }
    const h1 = [...document.querySelectorAll('h1')].filter(visible).length
    if (h1 !== 1) salida.push(`Debe haber un solo h1 y hay ${h1}`)
    if (movil) {
      for (const el of document.querySelectorAll('button, a[href], [role=button], input, select, summary')) {
        if (!visible(el)) continue
        const r = el.getBoundingClientRect()
        if (r.width < 44 || r.height < 44) {
          salida.push(`Objetivo táctil de ${Math.round(r.width)}×${Math.round(r.height)} px (< 44): ${describir(el)}`)
        }
      }
    }
    return salida
  }, movil)

  // Foco visible en `--amarilla`: se tabula por los primeros controles y se mira el contorno calculado.
  await pagina.evaluate(() => {
    document.activeElement?.blur()
    window.scrollTo(0, 0)
  })
  const amarilla = await pagina.evaluate(() => {
    const probe = document.createElement('i')
    probe.style.color = getComputedStyle(document.documentElement).getPropertyValue('--amarilla')
    document.body.appendChild(probe)
    const color = getComputedStyle(probe).color
    probe.remove()
    return color
  })
  for (let i = 0; i < 25; i += 1) {
    await pagina.keyboard.press('Tab')
    const foco = await pagina.evaluate((amarilla) => {
      const el = document.activeElement
      if (!el || el === document.body) return null
      const e = getComputedStyle(el)
      const bien = e.outlineStyle !== 'none' && parseFloat(e.outlineWidth) > 0 && e.outlineColor === amarilla
      return bien ? 'ok' : `${el.tagName.toLowerCase()} «${(el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 30)}» (contorno ${e.outlineStyle} ${e.outlineColor})`
    }, amarilla)
    if (foco === null) break
    if (foco !== 'ok') problemas.push(`El foco no se ve en --amarilla en ${foco}`)
  }
  await pagina.evaluate(() => {
    document.activeElement?.blur()
    window.scrollTo(0, 0)
  })
  return [...new Set(problemas)]
}

const raiz = fileURLToPath(new URL('..', import.meta.url))
const destino = fileURLToPath(new URL('../capturas/', import.meta.url))

// Enlazar un momento (T903): `?minuto=73` abre la final en 1-1, con las alertas anteriores en el
// Vestuario, y el botón de cada tarjeta copia un enlace con `?minuto=`. `ruta` es la del partido
// (con `#` en modo estático).
async function momentoEnlazado(navegador, url, etiqueta, fallos) {
  const pagina = await navegador.newPage({ viewport: PANTALLAS.escritorio })
  try {
    // El portapapeles de Chromium sin permisos no deja leer: se anota lo que se escribe.
    await pagina.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: { writeText: async (texto) => void (window.__copiado = texto) },
      })
    })
    await pagina.goto(url, { waitUntil: 'networkidle' })
    await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })
    await pagina.waitForFunction(
      () => document.querySelector('h1')?.textContent === 'España 1, Inglaterra 1',
      undefined,
      { timeout: 10_000 },
    )
    const vestuario = pagina.getByRole('complementary', { name: 'Vestuario' })
    const tarjetas = vestuario.locator('li')
    if ((await tarjetas.count()) === 0) fallos.push(`${etiqueta}: el Vestuario no trae alertas anteriores`)
    const boton = vestuario.getByRole('button', { name: /^Copiar enlace a este momento/ }).first()
    await boton.click()
    const aviso = vestuario.getByText('Enlace copiado')
    await aviso.waitFor({ timeout: 2000 })
    await pagina.waitForTimeout(300)
    await tarjetas.first().screenshot({ path: `${destino}enlace-aviso-${etiqueta}.png` })
    await pagina.screenshot({ path: `${destino}enlace-${etiqueta}.png` })
    const copiado = await pagina.evaluate(() => window.__copiado)
    if (!/\?minuto=\d+(&periodo=[1-4])?$/.test(copiado ?? '')) fallos.push(`${etiqueta}: el enlace copiado no lleva ?minuto= (${copiado})`)
    if (url.includes('#') !== (copiado ?? '').includes('#/partido/'))
      fallos.push(`${etiqueta}: el enlace no respeta el router (${copiado})`)
    await aviso.waitFor({ state: 'detached', timeout: 4000 }).catch(() => {})
    if (await pagina.getByText('Enlace copiado').count()) fallos.push(`${etiqueta}: «Enlace copiado» no se va`)
    // Un minuto que no existe no rompe nada.
    await pagina.goto(url.replace('minuto=73', 'minuto=abc'), { waitUntil: 'networkidle' })
    await pagina.locator('h1').first().waitFor()
  } catch (error) {
    fallos.push(`enlace ${etiqueta}: ${error.message}`)
  }
  await pagina.close()
}

// T2702 · Con `?minuto=43` el marcador no enseña el resultado final ni un segundo: al primer
// pintado ya está en 0–0 con el esqueleto del reloj. Captura `partido-minuto-primer-pintado`.
// Sin `minuto`, enseña 2–1 con los goleadores de los tiros.
async function marcadorAlAbrir(navegador, base, fallos) {
  const pagina = await navegador.newPage({ viewport: PANTALLAS.escritorio })
  try {
    await pagina.goto(`${base}/partido/3943043?minuto=43`, { waitUntil: 'domcontentloaded' })
    const marcador = pagina.getByRole('region', { name: 'Marcador' })
    await marcador.waitFor({ timeout: 30_000 })
    const titulo = await marcador.locator('h1').textContent()
    await pagina.screenshot({ path: `${destino}partido-minuto-primer-pintado.png` })
    if (titulo !== 'España 0, Inglaterra 0')
      fallos.push(`marcador con ?minuto=: al primer pintado dice «${titulo}», no 0–0`)
    await pagina.goto(`${base}/partido/3943043`, { waitUntil: 'networkidle' })
    await pagina.getByRole('region', { name: 'Marcador' }).locator('li').first().waitFor({ timeout: 10_000 })
    const goleadores = await pagina.getByRole('region', { name: 'Marcador' }).locator('li').count()
    if (goleadores !== 3) fallos.push(`marcador sin replay: ${goleadores} goleadores, esperaba 3`)
  } catch (error) {
    fallos.push(`marcador al abrir: ${error.message}`)
  }
  await pagina.close()
}

// Tarjetas y cambios: el replay canta la amarilla de Kane (24') con su rótulo y el doble
// cambio de España del 67' con el cartel del cuarto árbitro. La marca `pizarra:congela-momento`
// lo deja en pantalla y las animaciones se adelantan a 1,4 s, con todo ya entrado.
// Capturas `partido-tarjeta-<pantalla>` y `partido-cambio-<pantalla>`.
async function momentosDelPartido(navegador, base, fallos) {
  for (const [pantalla, viewport] of [
    ['escritorio', PANTALLAS.escritorio],
    ['movil', PANTALLAS.movil],
  ]) {
    const pagina = await navegador.newPage({ viewport })
    try {
      for (const [clase, minuto, texto] of [
        ['tarjeta', 23, 'Kane'],
        ['cambio', 66, 'Oyarzabal'],
      ]) {
        await pagina.goto(`${base}/partido/3943043?minuto=${minuto}`, { waitUntil: 'networkidle' })
        await pagina.evaluate(() => sessionStorage.setItem('pizarra:congela-momento', '1'))
        await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })
        await pagina.getByRole('button', { name: '×10', exact: true }).click()
        await pagina.getByRole('button', { name: 'Reproducir', exact: true }).click()
        const momento = pagina.locator(`[data-momento="${clase}"]`)
        await momento.waitFor({ timeout: 30_000 })
        await pagina.getByRole('button', { name: 'Pausar', exact: true }).click()
        await pagina.evaluate(() => {
          // Solo las del rótulo y el sitio de la tarjeta: el resto del campo sigue como está.
          for (const animacion of document.getAnimations()) {
            if (!animacion.effect?.target?.closest?.('[data-momento], g[data-tarjeta]')) continue
            animacion.pause()
            animacion.currentTime = 1400
          }
        })
        const dice = await momento.textContent()
        if (!dice.includes(texto)) fallos.push(`${clase} ${pantalla}: el rótulo dice «${dice}», sin «${texto}»`)
        await momento.scrollIntoViewIfNeeded()
        await pagina.screenshot({ path: `${destino}partido-${clase}-${pantalla}.png` })
        await pagina.evaluate(() => sessionStorage.removeItem('pizarra:congela-momento'))
      }
    } catch (error) {
      fallos.push(`tarjetas y cambios ${pantalla}: ${error.message}`)
    }
    await pagina.close()
  }
}

// Modo televisión (T1003): F lo activa (Playwright no entra en pantalla completa real: vale el
// respaldo del viewport), el rótulo de la última alerta se ve, los controles se esconden a los 3 s
// y vuelven al mover el ratón, y Esc sale. Capturas `partido-tele-escritorio-fhd` (1920 × 1080),
// `partido-tele-escritorio` (1440 × 900) y `partido-tele-movil` (horizontal, 844 × 390). En las
// tres, con los controles visibles y escondidos: el campo no cruza la caja de los controles, sus
// márgenes laterales difieren 2 px como mucho, llega al alto disponible o al ancho completo, y
// no cambia de tamaño al esconderse los controles (T1201).
async function modoTele(navegador, base, fallos) {
  const vistas = {
    'escritorio-fhd': { width: 1920, height: 1080 },
    escritorio: PANTALLAS.escritorio,
    movil: { width: 844, height: 390 },
  }
  // Cajas del campo, de su contenedor y de los controles, para las comprobaciones de la maqueta.
  const cajas = (pagina) =>
    pagina.evaluate(() => {
      const caja = (el) => {
        const r = el.getBoundingClientRect()
        return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height }
      }
      const campo = document.querySelector('[data-modo-tele] svg[role=group]')
      const grupo = [...document.querySelectorAll('[data-modo-tele] [role=group]')].find(
        (el) => el.getAttribute('aria-label') === 'Replay',
      )
      return {
        campo: caja(campo),
        contenedor: caja(document.querySelector('[data-tele-campo]')),
        controles: caja(grupo),
        ancho: innerWidth,
      }
    })
  const comprobarMaqueta = (c, donde, estado, fallos) => {
    const cruza =
      c.campo.left < c.controles.right &&
      c.controles.left < c.campo.right &&
      c.campo.top < c.controles.bottom &&
      c.controles.top < c.campo.bottom
    if (cruza) fallos.push(`${donde} (${estado}): la caja de los controles cruza la del campo`)
    const izquierda = c.campo.left
    const derecha = c.ancho - c.campo.right
    if (Math.abs(izquierda - derecha) > 2) {
      fallos.push(`${donde} (${estado}): márgenes laterales del campo distintos (${izquierda.toFixed(1)} y ${derecha.toFixed(1)} px)`)
    }
    const llegaAlto = c.campo.height >= c.contenedor.height - 2
    const llegaAncho = c.campo.width >= c.ancho - 2
    if (!llegaAlto && !llegaAncho) fallos.push(`${donde} (${estado}): el campo no llega al alto disponible ni al ancho completo`)
  }
  for (const [pantalla, viewport] of Object.entries(vistas)) {
    const pagina = await navegador.newPage({ viewport })
    const donde = `tele ${pantalla}`
    try {
      await pagina.goto(`${base}/partido/3943043?minuto=73`, { waitUntil: 'networkidle' })
      await pagina.locator('[data-descargado="true"]').waitFor({ timeout: 60_000 })
      await pagina.waitForFunction(
        () => document.querySelector('h1')?.textContent === 'España 1, Inglaterra 1',
        undefined,
        { timeout: 10_000 },
      )
      await pagina.getByRole('button', { name: 'Pantalla completa' }).waitFor()
      await pagina.keyboard.press('f')
      const tele = pagina.locator('[data-modo-tele]')
      await tele.waitFor({ timeout: 5000 })
      const rotulo = tele.getByRole('status').filter({ has: pagina.locator('h2') })
      await rotulo.waitFor({ timeout: 5000 })
      await pagina.waitForTimeout(700) // que acabe de entrar desde la izquierda
      await pagina.evaluate(() => document.fonts.ready)
      await pagina.screenshot({ path: `${destino}partido-tele-${pantalla}.png` })
      const sobra = await pagina.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      )
      if (sobra > 0) fallos.push(`${donde}: ${sobra}px de scroll horizontal`)
      for (const problema of await comprobarAccesibilidad(pagina, { movil: pantalla === 'movil' })) {
        fallos.push(`${donde}: ${problema}`)
      }
      // El campo cabe entero y mantiene el 3:2.
      const medidas = await pagina.evaluate(() => {
        const r = document.querySelector('[data-modo-tele] svg[role=group]').getBoundingClientRect()
        return { ancho: r.width, alto: r.height, abajo: r.bottom, alturaVentana: innerHeight }
      })
      if (Math.abs(medidas.ancho / medidas.alto - 1.5) > 0.02) fallos.push(`${donde}: el campo no es 3:2`)
      if (medidas.abajo > medidas.alturaVentana + 1) fallos.push(`${donde}: el campo se sale de la pantalla`)
      const conControles = await cajas(pagina)
      comprobarMaqueta(conControles, donde, 'controles visibles', fallos)

      // Los controles se esconden a los 3 s y vuelven al mover el ratón.
      const controles = tele.getByRole('group', { name: 'Replay' })
      const opacidad = () => controles.evaluate((el) => getComputedStyle(el.parentElement).opacity)
      await pagina.waitForTimeout(3600)
      if ((await opacidad()) !== '0') fallos.push(`${donde}: los controles no se esconden a los 3 s`)
      const sinControles = await cajas(pagina)
      comprobarMaqueta(sinControles, donde, 'controles escondidos', fallos)
      if (
        Math.abs(sinControles.campo.height - conControles.campo.height) > 0.5 ||
        Math.abs(sinControles.campo.width - conControles.campo.width) > 0.5
      ) {
        fallos.push(`${donde}: el campo cambia de tamaño al esconderse los controles`)
      }
      // Pasados ~6,5 s desde que entró el rótulo (la comprobación de accesibilidad ya gastó parte).
      await rotulo.waitFor({ state: 'detached', timeout: 4000 }).catch(() => {})
      if (await rotulo.count()) fallos.push(`${donde}: el rótulo sigue pasados ~6 s`)
      await pagina.mouse.move(50, 50)
      await pagina.mouse.move(120, 90)
      await pagina.waitForTimeout(500)
      if ((await opacidad()) !== '1') fallos.push(`${donde}: los controles no vuelven al mover el ratón`)

      // Esc sale; F vuelve a entrar y F otra vez sale.
      // (Entre pulsaciones se espera a que la pantalla completa, si el navegador la da, se asiente.)
      await pagina.keyboard.press('Escape')
      await tele.waitFor({ state: 'detached', timeout: 3000 })
      await pagina.waitForTimeout(500)
      await pagina.keyboard.press('f')
      await tele.waitFor({ timeout: 3000 })
      await pagina.waitForTimeout(500)
      await pagina.keyboard.press('f')
      await tele.waitFor({ state: 'detached', timeout: 3000 })
      await pagina.waitForTimeout(500)

      if (pantalla === 'escritorio') {
        // Sin movimiento, el rótulo aparece sin desplazarse.
        await pagina.emulateMedia({ reducedMotion: 'reduce' })
        await pagina.keyboard.press('f')
        await rotulo.waitFor({ timeout: 5000 })
        const animacion = await rotulo.evaluate((el) => getComputedStyle(el).animationName)
        if (animacion !== 'none') fallos.push(`${donde}: con reduced-motion el rótulo se anima (${animacion})`)
      }
    } catch (error) {
      fallos.push(`${donde}: ${error.message}`)
    }
    await pagina.close()
  }
}

// T2303 · «No encontramos esta jugada» y la API caída (marca `pizarra:sin-conexion`): capturas
// `sin-conexion-*` con el aviso y «Reintentar», y comprobación de `prefers-reduced-motion`.
async function sinConexion(navegador, base, fallos) {
  for (const pantalla of ['escritorio', 'movil']) {
    const donde = `sin-conexion ${pantalla}`
    const pagina = await navegador.newPage({ viewport: PANTALLAS[pantalla], reducedMotion: 'reduce' })
    try {
      await pagina.addInitScript(() => sessionStorage.setItem('pizarra:sin-conexion', 'partido'))
      await pagina.goto(base + RUTAS.partido, { waitUntil: 'networkidle' })
      const aviso = pagina.getByRole('alert')
      await aviso.getByText('No hay conexión con la API.').waitFor({ timeout: 8000 })
      await pagina.evaluate(() => document.fonts.ready)
      await pagina.screenshot({ path: `${destino}sin-conexion-${pantalla}.png` })
      const sobra = await pagina.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      )
      if (sobra > 0) fallos.push(`${donde}: ${sobra}px de scroll horizontal`)
      for (const problema of await comprobarAccesibilidad(pagina, { movil: pantalla === 'movil' })) {
        fallos.push(`${donde}: ${problema}`)
      }
      // Con `reduce`, ninguna animación ni transición sigue corriendo en el aviso ni en su botón.
      const animadas = await pagina.evaluate(() => document.getAnimations().length)
      if (animadas > 0) fallos.push(`${donde}: con reduced-motion hay ${animadas} animaciones`)
      await pagina.evaluate(() => sessionStorage.removeItem('pizarra:sin-conexion'))
      await aviso.getByRole('button', { name: 'Reintentar' }).click()
      await aviso.waitFor({ state: 'detached', timeout: 8000 })
    } catch (error) {
      fallos.push(`${donde}: ${error.message}`)
    }
    await pagina.close()
  }
}

// Modo estático (demo de GitHub Pages, T702): el recorrido de `demo.mjs` con capturas de
// cada paso, en escritorio y móvil, sobre una exportación de la final hecha con T701.
async function variantEstatica(navegador, fallos) {
  const carpeta = exportarPrueba()
  const demo = await servirDemo(carpeta)
  try {
    await momentoEnlazado(navegador, `${demo.base}/#/partido/3943043?minuto=73`, 'estatico', fallos)
    for (const pantalla of ['escritorio', 'movil']) {
      const pagina = await navegador.newPage({ viewport: PANTALLAS[pantalla] })
      try {
        await recorrer(pagina, demo.base, async (momento) => {
          await pagina.waitForTimeout(300)
          await pagina.screenshot({ path: `${destino}estatico-${momento}-${pantalla}.png`, fullPage: true })
          const sobra = await pagina.evaluate(
            () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
          )
          if (sobra > 0) fallos.push(`estatico-${momento} ${pantalla}: ${sobra}px de scroll horizontal`)
          for (const problema of await comprobarAccesibilidad(pagina, { movil: pantalla === 'movil' })) {
            fallos.push(`estatico-${momento} ${pantalla}: ${problema}`)
          }
        })
      } catch (error) {
        fallos.push(`estático ${pantalla}: ${error.message}`)
      }
      await pagina.close()
    }
  } finally {
    await demo.servidor.close()
    rmSync(carpeta, { recursive: true, force: true })
  }
}

// Las capturas no dependen de la API aunque el entorno la tenga configurada.
process.env.VITE_API_URL = ''
const servidor = await createServer({ root: raiz, server: { port: 5199, strictPort: false } })
await servidor.listen()
const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
const fallos = []
let navegador

try {
  await mkdir(destino, { recursive: true })
  for (const malo of await comprobarContrastes()) fallos.push(malo)
  navegador = await chromium.launch()
  for (const [pantalla, viewport] of Object.entries(PANTALLAS)) {
    const pagina = await navegador.newPage({ viewport })
    const consola = [] // errores de la ruta actual
    const anotar = (texto) => {
      consola.push(texto)
      fallos.push(`${pantalla}: ${texto}`)
    }
    pagina.on('pageerror', (error) => anotar(error.message))
    pagina.on('console', (mensaje) => {
      if (mensaje.type() === 'error') anotar(mensaje.text())
    })
    for (const [nombre, ruta] of Object.entries(RUTAS)) {
      consola.length = 0
      await pagina.goto(base + ruta, { waitUntil: 'networkidle' })
      try {
        await pagina.locator('h1').first().waitFor({ state: 'attached' })
      } catch (error) {
        console.error(`No aparece el h1 en ${ruta} (${pantalla}). Errores de consola:`)
        console.error(consola.join('\n') || '(ninguno)')
        throw error
      }
      await pagina.evaluate(() => document.fonts.ready)
      await esperarAnimaciones(pagina)
      if (nombre === 'como-funciona') await comoFunciona(pagina, fallos)
      // La primera es lo que se ve al entrar; la segunda, la página entera.
      await pagina.screenshot({ path: `${destino}${nombre}-${pantalla}.png` })
      await pagina.screenshot({ path: `${destino}${nombre}-${pantalla}-completa.png`, fullPage: true })
      const medir = async (vista) => {
        const sobra = await pagina.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        )
        if (sobra > 0) fallos.push(`${vista} ${pantalla}: ${sobra}px de scroll horizontal`)
      }
      await medir(nombre)
      for (const problema of await comprobarAccesibilidad(pagina, { movil: pantalla === 'movil' })) {
        fallos.push(`${nombre} ${pantalla}: ${problema}`)
      }
      if (nombre === 'inicio') await datoTorneo(pagina, pantalla, fallos, destino)
      if (nombre === 'inicio-copa-america' || nombre === 'torneo-copa-america') {
        const donde = `${nombre} ${pantalla}`
        const copa = pagina.getByRole('button', { name: 'Copa América 2024', exact: true })
        if ((await copa.getAttribute('aria-pressed')) !== 'true') fallos.push(`${donde}: el selector no marca la Copa América`)
        if ((await pagina.title()) !== 'TacticFox' && !(await pagina.title()).endsWith('· TacticFox')) {
          fallos.push(`${donde}: el título de la pestaña no es TacticFox`)
        }
        // Todo texto que dice «Euro» sale del torneo: fuera del propio selector no debe quedar ninguno.
        const resto = await pagina.evaluate(() => {
          const copia = document.body.cloneNode(true)
          copia.querySelectorAll('[data-selector-torneo]').forEach((nodo) => nodo.remove())
          return copia.textContent ?? ''
        })
        if (/Euro/.test(resto)) fallos.push(`${donde}: queda un texto de la Euro`)
      }
      if (nombre === 'inicio-copa-america') {
        const donde = `${nombre} ${pantalla}`
        for (const titulo of ['Cuartos de final', 'Semifinales', 'Tercer puesto', 'Final']) {
          if ((await pagina.getByRole('heading', { name: titulo, exact: true }).count()) < 1) fallos.push(`${donde}: falta «${titulo}» en el cuadro`)
        }
        if ((await pagina.getByRole('heading', { name: 'Octavos de final' }).count()) !== 0) fallos.push(`${donde}: la Copa América no tiene octavos`)
        for (const grupo of ['A', 'B', 'C', 'D']) {
          if ((await pagina.getByRole('heading', { name: `Grupo ${grupo}`, exact: true }).count()) !== 1) fallos.push(`${donde}: falta el grupo ${grupo}`)
        }
        if ((await pagina.getByRole('heading', { name: 'Grupo E', exact: true }).count()) !== 0) fallos.push(`${donde}: sobra el grupo E`)
        // El torneo se mantiene al navegar: los enlaces a partidos y a la tabla llevan `?torneo=`.
        const enlace = await pagina.locator('a[href*="/partido/3943204"]').first().getAttribute('href')
        if (!enlace?.includes('torneo=copa_america2024')) fallos.push(`${donde}: el enlace a la final pierde el torneo («${enlace}»)`)
      }
      if (nombre === 'jugador') {
        await paginaJugador(pagina, async (momento) => {
          await pagina.waitForTimeout(200)
          await pagina.screenshot({ path: `${destino}${nombre}-${momento}-${pantalla}.png`, fullPage: true })
          await medir(`${nombre}-${momento}`)
        })
        await selectorComparar(pagina, async (momento) => {
          await pagina.waitForTimeout(200)
          await pagina.screenshot({ path: `${destino}comparar-${momento}-${pantalla}.png` })
          await medir(`comparar-${momento}`)
        })
      }
      if (nombre === 'partido' && (await pagina.locator('[data-subido]').count()) !== 0) {
        fallos.push(`partido ${pantalla}: la final de la Euro lleva la franja de partido subido`)
      }
      if (nombre === 'partido-subido') {
        const donde = `partido-subido ${pantalla}`
        if ((await pagina.locator('[data-subido]').count()) !== 1) fallos.push(`${donde}: falta la franja «Partido subido por ti»`)
        await pagina.getByText('Partido subido por ti').first().waitFor({ timeout: 5000 })
        // Sin banderas ni selecciones conocidas: escudo genérico y siglas por iniciales.
        if ((await pagina.locator('[data-escudo="generico"]').count()) < 2) fallos.push(`${donde}: faltan los escudos genéricos`)
        for (const sigla of ['DA', 'RM']) {
          if ((await pagina.getByText(sigla, { exact: true }).count()) < 1) fallos.push(`${donde}: falta la sigla ${sigla}`)
        }
      }
      if (nombre === 'partido-tanda') {
        const donde = `partido-tanda ${pantalla}`
        await pagina.getByText('(4–5 pen.)').first().waitFor({ timeout: 5000 })
        const lector = await pagina.locator('h1.solo-lectores').first().textContent()
        if (!lector?.includes('Pasa Inglaterra en los penaltis, 4 a 5')) fallos.push(`${donde}: falta el texto para lectores de pantalla («${lector}»)`)
      }
      if (nombre === 'mi-partido-wyscout-sin-xg') {
        const donde = `${nombre} ${pantalla}`
        await abrirPestana(pagina, 'Datos')
        await pagina.getByText('sin xG en los datos de origen').first().waitFor({ timeout: 5000 })
        const cara = await pagina.locator('li', { hasText: /^xG/ }).first().textContent()
        if (/\b0,00\b/.test(cara ?? '')) fallos.push(`${donde}: la tarjeta de xG pone 0 en vez de «sin xG»`)
      }
      if (nombre === 'mi-partido') {
        await miPartido(pagina, fallos, async (momento) => {
          await pagina.waitForTimeout(200)
          await pagina.screenshot({ path: `${destino}${nombre}-${momento}-${pantalla}.png`, fullPage: true })
          await medir(`${nombre}-${momento}`)
          for (const problema of await comprobarAccesibilidad(pagina, { movil: pantalla === 'movil' })) {
            fallos.push(`${nombre}-${momento} ${pantalla}: ${problema}`)
          }
        })
      }
      if (nombre === 'comparar') {
        await paginaComparar(pagina, async (momento) => {
          await pagina.waitForTimeout(200)
          await pagina.screenshot({ path: `${destino}${nombre}-${momento}-${pantalla}.png`, fullPage: true })
          await medir(`${nombre}-${momento}`)
        })
      }
      if (nombre === 'partido') {
        // `directa`: sin la espera, para fotografiar algo que dura menos (la estela del balón).
        await replay(pagina, async (momento, entera = false, directa = false) => {
          if (!entera) await pagina.evaluate(() => window.scrollTo(0, 0))
          if (!directa) await pagina.waitForTimeout(400) // que terminen de trazarse las flechas
          await pagina.screenshot({ path: `${destino}${nombre}-${momento}-${pantalla}.png`, fullPage: entera })
          await medir(`${nombre}-${momento}`)
        })
        await seguimiento(pagina, base, async (momento, entera = false) => {
          await pagina.waitForTimeout(400)
          await pagina.screenshot({ path: `${destino}${nombre}-${momento}-${pantalla}.png`, fullPage: entera })
          await medir(`${nombre}-${momento}`)
        })
      }
    }
    if (pantalla === 'escritorio') {
      // Antes de los estados de carga y error: el de error deja un script de inicio que
      // rompe el informe en cada navegación posterior.
      await informeVisual(pagina, base, destino, fallos)
    }
    if (pantalla === 'escritorio') {
      // Estado de carga: con la marca, el informe de ejemplo no llega y se ve el esqueleto.
      await pagina.evaluate(() => sessionStorage.setItem('pizarra:carga-lenta', 'informe'))
      await pagina.goto(base + RUTAS.informe, { waitUntil: 'domcontentloaded' })
      try {
        await pagina.getByRole('status').first().waitFor({ timeout: 5000 })
        await pagina.screenshot({ path: `${destino}informe-carga-${pantalla}.png` })
      } catch {
        fallos.push('El informe no muestra el estado de carga')
      }
      await pagina.evaluate(() => sessionStorage.removeItem('pizarra:carga-lenta'))
      // Reintentar vuelve a pedir los datos: el informe de ejemplo falla una vez.
      await pagina.addInitScript(() => sessionStorage.setItem('pizarra:falla-una-vez', 'informe'))
      await pagina.goto(base + RUTAS.informe, { waitUntil: 'networkidle' })
      const reintentar = pagina.getByRole('alert').getByRole('button', { name: 'Reintentar' })
      await reintentar.waitFor()
      await pagina.screenshot({ path: `${destino}informe-error-${pantalla}.png` })
      await pagina.evaluate(() => sessionStorage.removeItem('pizarra:falla-una-vez'))
      await reintentar.click()
      try {
        await pagina.getByRole('link', { name: 'Volver al partido' }).waitFor({ timeout: 5000 })
        await pagina.getByRole('alert').waitFor({ state: 'detached', timeout: 5000 })
      } catch {
        fallos.push('Reintentar no vuelve a pedir el informe')
      }
    }
    if (pantalla === 'escritorio') {
      // `estadosSeleccion` acaba con un `addInitScript` que deja la marca de fallo puesta:
      // por eso va el último.
      await estadosRival(pagina, base, fallos)
      await estadosSeleccion(pagina, base, fallos)
    }
    if (pantalla === 'escritorio') {
      await momentoEnlazado(navegador, `${base}/partido/3943043?minuto=73`, 'normal', fallos)
      await marcadorAlAbrir(navegador, base, fallos)
      await momentosDelPartido(navegador, base, fallos)
    }
    if (pantalla === 'escritorio' && process.argv.includes('--entero')) {
      await pagina.goto(base + RUTAS.partido, { waitUntil: 'networkidle' })
      await entero(pagina)
    }
    await pagina.close()
  }
  await estadosConForma(navegador, base, fallos)
  await modoTele(navegador, base, fallos)
  await sinConexion(navegador, base, fallos)
  await comoFuncionaSinMovimiento(navegador, base, fallos)
  await variantEstatica(navegador, fallos)
} finally {
  await navegador?.close()
  await servidor.close()
}

if (fallos.length) {
  console.error(fallos.join('\n'))
  process.exit(1)
}
console.log(`Capturas en ${destino}`)
