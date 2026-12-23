// Prueba del aviso rápido de «Mi partido» (T1302).
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  comprobarAlineaciones,
  comprobarEventos,
  MAX_BYTES,
} from '../src/paginas/MiPartido/comprobar.ts'

const evento = { id: 'a', type: { name: 'Pass' }, period: 1, minute: 3, team: { name: 'Spain' } }
const seleccion = { team_id: 1, team_name: 'Spain', lineup: [] }

test('unos eventos de StatsBomb no dan aviso', () => {
  assert.equal(comprobarEventos(JSON.stringify([evento, evento])), null)
})

test('unas alineaciones de StatsBomb no dan aviso', () => {
  assert.equal(comprobarAlineaciones(JSON.stringify([seleccion, seleccion])), null)
})

test('lo que no es JSON se avisa', () => {
  assert.match(comprobarEventos('esto no es json') ?? '', /JSON válido/)
})

test('un JSON que no es una lista se avisa', () => {
  assert.match(comprobarEventos('{"id": 1}') ?? '', /lista/)
})

test('una lista vacía se avisa', () => {
  assert.match(comprobarEventos('[]') ?? '', /vacía/)
})

test('si falta un campo clave, dice cuál', () => {
  const { period: _, ...sinPeriodo } = evento
  const aviso = comprobarEventos(JSON.stringify([evento, sinPeriodo]))
  assert.match(aviso ?? '', /elemento 2/)
  assert.match(aviso ?? '', /«period»/)
})

test('unos eventos en el sitio de las alineaciones se avisan', () => {
  assert.match(comprobarAlineaciones(JSON.stringify([evento])) ?? '', /«team_id»/)
})

test('un elemento que no es un objeto se avisa', () => {
  assert.match(comprobarEventos('[1, 2]') ?? '', /no es un objeto/)
})

test('un fichero de más de 20 MB se avisa sin leerlo', () => {
  assert.match(comprobarEventos('[]', MAX_BYTES + 1) ?? '', /20 MB/)
})
