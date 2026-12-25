// Prueba de los enlaces a un momento del replay (T903), con los dos routers.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { enlaceAlMomento, leerMinuto, minutoDeEnlace } from '../src/replay/enlace.ts'

// El gol de Palmer está en el minuto 72 de los datos: se canta el 73'.
const alerta = { minuto: 72 }

test('el enlace usa el minuto que se canta', () => {
  assert.equal(minutoDeEnlace(alerta), 73)
})

test('BrowserRouter: la ruta cuelga del origen', () => {
  const entorno = { origin: 'https://pizarra.test', base: '/', estatico: false }
  assert.equal(enlaceAlMomento(3943043, alerta, entorno), 'https://pizarra.test/partido/3943043?minuto=73')
})

test('HashRouter: la ruta va tras el # y respeta la base de GitHub Pages', () => {
  const entorno = { origin: 'https://diaz2806.github.io', base: '/pizarra-ia/', estatico: true }
  assert.equal(
    enlaceAlMomento(3943043, alerta, entorno),
    'https://diaz2806.github.io/pizarra-ia/#/partido/3943043?minuto=73',
  )
})

test('una base sin barra final se corrige', () => {
  const entorno = { origin: 'https://x.test', base: '/app', estatico: false }
  assert.equal(enlaceAlMomento(1, alerta, entorno), 'https://x.test/app/partido/1?minuto=73')
})

test('leerMinuto acepta enteros de 0 a 130 y descarta el resto', () => {
  assert.equal(leerMinuto('73'), 73)
  assert.equal(leerMinuto('0'), 0)
  assert.equal(leerMinuto('130'), 130)
  for (const malo of [null, '', 'abc', '7.5', '-3', '131', '1000', ' 73', '73 ']) {
    assert.equal(leerMinuto(malo), undefined, `«${malo}»`)
  }
})

test('con la parte, el enlace la lleva y se lee de vuelta', async () => {
  const { enlaceAlMomento, leerPeriodo } = await import('../src/replay/enlace.ts')
  const entorno = { origin: 'https://x.dev', base: '/', estatico: false }
  assert.equal(
    enlaceAlMomento(3943043, { minuto: 47, periodo: 1 }, entorno),
    'https://x.dev/partido/3943043?minuto=48&periodo=1',
  )
  assert.equal(leerPeriodo('1'), 1)
  assert.equal(leerPeriodo('5'), undefined)
  assert.equal(leerPeriodo(null), undefined)
})
