// Prueba de la densidad del mapa de calor del jugador (T2002).
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { celdaMasCaliente, densidad } from '../src/componentes/JugadorMapa/densidad.ts'

test('con una sola acción, la celda más caliente es la suya', () => {
  // 24 × 16 celdas de 5 × 5: (62, 41) cae en la columna 12, fila 8.
  const d = densidad([{ x: 62, y: 41 }])
  assert.equal(celdaMasCaliente(d), 8 * 24 + 12)
})

test('en las esquinas del campo la celda más caliente es la de la esquina', () => {
  assert.equal(celdaMasCaliente(densidad([{ x: 0, y: 0 }])), 0)
  assert.equal(celdaMasCaliente(densidad([{ x: 120, y: 80 }])), 16 * 24 - 1)
})

test('sin acciones no hay celda caliente', () => {
  const d = densidad([])
  assert.equal(d.maximo, 0)
  assert.equal(celdaMasCaliente(d), -1)
})

test('varias acciones juntas calientan más su zona que una suelta', () => {
  const d = densidad([
    { x: 20, y: 20 },
    { x: 22, y: 21 },
    { x: 21, y: 19 },
    { x: 100, y: 60 },
  ])
  const caliente = celdaMasCaliente(d)
  assert.equal(Math.floor(caliente / 24), 4)
  assert.ok(caliente % 24 < 8)
})
