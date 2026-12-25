// Los dos 503 de la API (base sin actualizar y borrado sin escritura) se leen en español.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  TEXTO_503_BASE_SIN_ACTUALIZAR,
  TEXTO_503_BORRADO,
  textoDeError,
} from '../src/api/errores.ts'

test('un 503 con el motivo del servidor lo enseña tal cual', () => {
  const aviso = 'La base de datos no está al día: faltan 1 columnas de Gold (partido.origen).'
  assert.equal(textoDeError(503, aviso), aviso)
  const borrado = 'No se ha podido borrar el partido: no acepta escrituras.'
  assert.equal(textoDeError(503, borrado, 'DELETE'), borrado)
})

test('un 503 sin motivo de una consulta dice que la base no está al día', () => {
  assert.equal(textoDeError(503), TEXTO_503_BASE_SIN_ACTUALIZAR)
  assert.equal(textoDeError(503, '   ', 'GET'), TEXTO_503_BASE_SIN_ACTUALIZAR)
  assert.match(TEXTO_503_BASE_SIN_ACTUALIZAR, /no está al día/)
})

test('un 503 sin motivo del borrado dice que no hay escrituras', () => {
  assert.equal(textoDeError(503, undefined, 'DELETE'), TEXTO_503_BORRADO)
  assert.match(TEXTO_503_BORRADO, /no acepta escrituras/)
})

test('otro código sin motivo usa el código', () => {
  assert.equal(textoDeError(500), 'La API ha respondido 500')
})
