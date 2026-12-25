// Prueba de la imagen para compartir (T2001): el nombre del fichero y las medidas.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { ALTO_IMAGEN, ANCHO_IMAGEN, MAX_CARACTERES_TARJETA, nombreFichero, recortarParaTarjeta } from '../src/compartir.ts'

test('un texto corto cabe en la tarjeta tal cual', () => {
  assert.equal(recortarParaTarjeta('  España presionó más.  '), 'España presionó más.')
})

test('un texto largo se recorta en una palabra entera y con puntos suspensivos', () => {
  const largo = 'palabra '.repeat(200)
  const recortado = recortarParaTarjeta(largo)
  assert.ok(recortado.length <= MAX_CARACTERES_TARJETA)
  assert.ok(recortado.endsWith('palabra…'))
})

test('un texto largo sin espacios también se recorta', () => {
  const recortado = recortarParaTarjeta('x'.repeat(1000))
  assert.equal(recortado.length, MAX_CARACTERES_TARJETA)
})

test('la imagen es vertical, 1080 × 1350', () => {
  assert.equal(ANCHO_IMAGEN, 1080)
  assert.equal(ALTO_IMAGEN, 1350)
})

test('el nombre del fichero no lleva tildes ni signos', () => {
  assert.equal(nombreFichero('¿Cómo presionó cada selección?'), 'tacticfox-como-presiono-cada-seleccion.png')
})

test('una pregunta sin letras da un nombre por defecto', () => {
  assert.equal(nombreFichero('¿¿??'), 'tacticfox-respuesta.png')
})
