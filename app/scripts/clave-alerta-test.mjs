// Prueba de la clave de las alertas (T2605): la parte entra en la clave y las
// explicaciones antiguas, sin parte, se siguen encontrando.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { claveDeAlerta, explicacionDe } from '../src/replay/clave.ts'

const alerta = (periodo) => ({ minuto: 46, segundo: 10, tipo: 'presion', seleccion: 'España', periodo })

test('la clave incluye la parte y distingue las dos alertas', () => {
  assert.notEqual(claveDeAlerta(alerta(1)), claveDeAlerta(alerta(2)))
})

test('sin parte la clave es la de siempre', () => {
  assert.equal(claveDeAlerta(alerta(undefined)), '46-10-presion-España')
  assert.equal(claveDeAlerta(alerta(null)), '46-10-presion-España')
})

test('una explicación guardada sin parte se sigue encontrando', () => {
  const vieja = { texto: 'vieja' }
  const explicaciones = { '46-10-presion-España': vieja }
  assert.equal(explicacionDe(explicaciones, alerta(1)), vieja)
  assert.equal(explicacionDe(explicaciones, alerta(2)), vieja)
})

test('la explicación con parte gana a la vieja y no se mezcla con la otra parte', () => {
  const vieja = { texto: 'vieja' }
  const primera = { texto: 'primera' }
  const explicaciones = { '46-10-presion-España': vieja, [claveDeAlerta(alerta(1))]: primera }
  assert.equal(explicacionDe(explicaciones, alerta(1)), primera)
  assert.equal(explicacionDe(explicaciones, alerta(2)), vieja)
  assert.equal(explicacionDe({ [claveDeAlerta(alerta(1))]: primera }, alerta(2)), undefined)
})
