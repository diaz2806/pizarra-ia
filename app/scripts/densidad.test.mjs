// Prueba de la densidad del mapa de calor del jugador (T2002).
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { COLUMNAS, FILAS, densidad } from '../src/componentes/JugadorMapa/densidad.ts'

const celdaMasCaliente = (d) => d.valores.indexOf(Math.max(...d.valores))

test('con una sola acción, la celda más caliente es la suya', () => {
  // x = 62 → columna 12 (5 unidades por celda); y = 33 → fila 6.
  const d = densidad([{ x: 62, y: 33 }])
  assert.equal(d.valores.length, COLUMNAS * FILAS)
  assert.equal(celdaMasCaliente(d), 6 * COLUMNAS + 12)
  assert.equal(d.valores[celdaMasCaliente(d)], 1)
})

test('las celdas vecinas son menos calientes y todo está entre 0 y 1', () => {
  const d = densidad([{ x: 62, y: 33 }])
  assert.ok(d.valores[6 * COLUMNAS + 13] < 1)
  assert.ok(d.valores.every((v) => v >= 0 && v <= 1))
})

test('la zona con más acciones es la más caliente', () => {
  const d = densidad([
    { x: 10, y: 10 },
    { x: 100, y: 60 },
    { x: 101, y: 61 },
    { x: 99, y: 59 },
  ])
  const mejor = celdaMasCaliente(d)
  assert.ok(Math.floor(mejor / COLUMNAS) >= 10 && mejor % COLUMNAS >= 18)
})

test('sin acciones no hay calor', () => {
  assert.ok(densidad([]).valores.every((v) => v === 0))
})
