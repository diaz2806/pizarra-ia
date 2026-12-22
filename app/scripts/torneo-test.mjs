// Prueba del orden de la tabla «La Euro en datos»: lo único que el front hace con las cifras.
// Se lanza con `npm --prefix app test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { invertir, ordenar } from '../src/paginas/Torneo/ordenar.ts'

const filas = [
  { nombre: 'Italia', goles: 3, ppda: 9.5 },
  { nombre: 'Albania', goles: 3, ppda: null },
  { nombre: 'España', goles: 15, ppda: 8.4 },
  { nombre: 'Georgia', goles: 0, ppda: 13.9 },
  { nombre: 'Alemania', goles: 10, ppda: null },
]
const nombres = (lista) => lista.map((f) => f.nombre)
const por = (campo, direccion) =>
  nombres(ordenar(filas, (f) => f[campo], direccion, (f) => f.nombre))

test('de mayor a menor, y los empates por nombre', () => {
  assert.deepEqual(por('goles', 'desc'), ['España', 'Alemania', 'Albania', 'Italia', 'Georgia'])
})

test('de menor a mayor', () => {
  assert.deepEqual(por('goles', 'asc'), ['Georgia', 'Albania', 'Italia', 'Alemania', 'España'])
})

test('lo que no tiene valor va siempre al final, en cualquier dirección', () => {
  assert.deepEqual(por('ppda', 'asc'), ['España', 'Italia', 'Georgia', 'Albania', 'Alemania'])
  assert.deepEqual(por('ppda', 'desc'), ['Georgia', 'Italia', 'España', 'Albania', 'Alemania'])
})

test('por texto, con el orden del español', () => {
  assert.deepEqual(por('nombre', 'asc'), ['Albania', 'Alemania', 'España', 'Georgia', 'Italia'])
  assert.deepEqual(por('nombre', 'desc'), ['Italia', 'Georgia', 'España', 'Alemania', 'Albania'])
})

test('no toca la lista original', () => {
  const antes = nombres(filas)
  ordenar(filas, (f) => f.goles, 'desc', (f) => f.nombre)
  assert.deepEqual(nombres(filas), antes)
})

test('invertir cambia la dirección', () => {
  assert.equal(invertir('asc'), 'desc')
  assert.equal(invertir('desc'), 'asc')
})
