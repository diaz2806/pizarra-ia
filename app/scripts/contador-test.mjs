// Prueba de la cuenta de las tarjetas (T2003): empieza en 0 y acaba en el valor exacto.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { DURACION_CUENTA, textoContando } from '../src/componentes/Contador/contar.ts'

test('dura 600 ms', () => {
  assert.equal(DURACION_CUENTA, 600)
})

test('al empezar todo está a cero, con los mismos decimales', () => {
  assert.equal(textoContando('0,45', 0), '0,00')
  assert.equal(textoContando('12 de 15', 0), '0 de 0')
  assert.equal(textoContando("90'", 0), "0'")
})

test('al acabar el texto es exactamente el de los datos', () => {
  for (const texto of ['0,45', '1,10', '12 de 15', "90'", '—', '2,0']) {
    assert.equal(textoContando(texto, 1), texto)
    assert.equal(textoContando(texto, 1.2), texto)
  }
})

test('a mitad de cuenta los números van por la mitad y no cambian de forma', () => {
  assert.equal(textoContando('1,50', 0.5), '0,75')
  assert.equal(textoContando('10 de 20', 0.5), '5 de 10')
})

test('un progreso negativo cuenta como cero', () => {
  assert.equal(textoContando('8', -1), '0')
})
