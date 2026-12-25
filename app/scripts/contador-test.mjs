// Prueba del recuento de las cifras grandes (T2003).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { DURACION_MS, esContable, fotograma } from '../src/componentes/Contador/contar.ts'

test('el valor final es exactamente el de los datos, con los mismos decimales', () => {
  for (const valor of ['0,45', '1,20', '12', "90'", '0,00', '3,141']) {
    assert.equal(fotograma(valor, DURACION_MS), valor)
    assert.equal(fotograma(valor, DURACION_MS + 500), valor)
  }
})

test('empieza en 0 con los decimales del valor y crece sin pasarse', () => {
  assert.equal(fotograma('1,20', 0), '0,00')
  assert.equal(fotograma("90'", 0), "0'")
  let anterior = -1
  for (let t = 0; t <= DURACION_MS; t += 50) {
    const n = Number(fotograma('2,50', t).replace(',', '.'))
    assert.ok(n >= anterior && n <= 2.5)
    anterior = n
  }
})

test('lo que no es un número simple no se cuenta', () => {
  assert.equal(esContable('5 de 7'), false)
  assert.equal(esContable('—'), false)
  assert.equal(fotograma('5 de 7', 100), '5 de 7')
  assert.equal(esContable('0,45'), true)
})
