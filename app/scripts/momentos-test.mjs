// Prueba de las tarjetas y los cambios que canta El campo (`src/replay/momentos.ts`).
// Se lanza con `npm --prefix app run test`.
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { anotar, MISMO_CAMBIO, tarjetaDe } from '../src/replay/momentos.ts'

let n = 0
const jugada = (t, tipo, seleccion, jugador, extra = {}) => ({
  n: n++,
  t,
  periodo: 2,
  minuto: Math.floor(t / 60),
  segundo: t % 60,
  tipo,
  seleccion,
  jugador,
  x: 50,
  y: 40,
  fin_x: null,
  fin_y: null,
  xg: null,
  resultado: null,
  ...extra,
})

test('las tarjetas salen de las faltas y las conductas, no de otros resultados', () => {
  assert.equal(tarjetaDe({ tipo: 'Foul Committed', resultado: 'Yellow Card' }), 'amarilla')
  assert.equal(tarjetaDe({ tipo: 'Bad Behaviour', resultado: 'Second Yellow' }), 'segunda')
  assert.equal(tarjetaDe({ tipo: 'Foul Committed', resultado: 'Red Card' }), 'roja')
  assert.equal(tarjetaDe({ tipo: 'Foul Committed', resultado: null }), undefined)
  assert.equal(tarjetaDe({ tipo: 'Pass', resultado: 'Yellow Card' }), undefined)
})

test('los cambios seguidos de una selección van en un solo cartel', () => {
  const momentos = []
  anotar(momentos, jugada(100, 'Pass', 'Spain', 'Rodri'))
  anotar(momentos, jugada(4000, 'Substitution', 'Spain', 'Morata', { entra: 'Oyarzabal' }))
  anotar(momentos, jugada(4000 + MISMO_CAMBIO, 'Substitution', 'Spain', 'Yamal', { entra: 'Merino' }))
  anotar(momentos, jugada(4010, 'Substitution', 'England', 'Kane', { entra: 'Watkins' }))
  anotar(momentos, jugada(4200, 'Substitution', 'England', 'Mainoo', { entra: 'Palmer' }))
  anotar(momentos, jugada(4300, 'Foul Committed', 'England', 'Stones', { resultado: 'Yellow Card' }))

  assert.deepEqual(
    momentos.map((m) => (m.clase === 'cambio' ? m.cambios.map((c) => `${c.sale}>${c.entra}`) : m.tarjeta)),
    [['Morata>Oyarzabal', 'Yamal>Merino'], ['Kane>Watkins'], ['Mainoo>Palmer'], 'amarilla'],
  )
})

test('un cambio sin quien entra (un origen que no lo trae) sale igual', () => {
  const momentos = []
  anotar(momentos, jugada(10, 'Substitution', 'Spain', 'Morata'))
  assert.deepEqual(momentos[0].cambios, [{ sale: 'Morata', entra: null }])
})
