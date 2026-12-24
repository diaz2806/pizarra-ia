// Prueba de «Compartir una respuesta como imagen» (T2001): qué respuestas se comparten y el
// nombre del PNG. Se lanza con `npm --prefix app run test`.
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { ALTO_IMAGEN, ANCHO_IMAGEN, nombreImagen, sePuedeCompartir } from '../src/compartir.ts'

test('solo se comparten las respuestas verificadas', () => {
  assert.equal(sePuedeCompartir({ verificada: true }), true)
  assert.equal(sePuedeCompartir({ verificada: false }), false)
})

test('la imagen es vertical de 1080 × 1350', () => {
  assert.equal(ANCHO_IMAGEN, 1080)
  assert.equal(ALTO_IMAGEN, 1350)
})

test('el nombre del fichero no lleva tildes, espacios ni signos', () => {
  assert.equal(nombreImagen('España Inglaterra'), 'tacticfox-espana-inglaterra.png')
  assert.equal(nombreImagen('Países Bajos'), 'tacticfox-paises-bajos.png')
  assert.equal(nombreImagen('¿¡?!'), 'tacticfox-respuesta.png')
})
