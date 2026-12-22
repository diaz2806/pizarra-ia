// Pruebas del pulido de la revisión del 22/12 (T1001): la marca que congela el gol y el
// césped apagado de la capa Amenaza. Se lanza con `npm --prefix app run test`.
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { franja } from '../src/componentes/Campo/franja.ts'
import { retiene } from '../src/replay/gol.ts'

test('sin marca no se retiene ningún temporizador del gol', () => {
  assert.equal(retiene(null, 'cifra'), false)
  assert.equal(retiene(null, 'total'), false)
})

test('la marca «1» retiene la cifra y el final', () => {
  assert.equal(retiene('1', 'cifra'), true)
  assert.equal(retiene('1', 'total'), true)
})

test('la marca «cifra» deja pasar la cifra y retiene solo el final', () => {
  assert.equal(retiene('cifra', 'cifra'), false)
  assert.equal(retiene('cifra', 'total'), true)
})

test('el césped normal alterna sus dos verdes', () => {
  assert.deepEqual(franja(0, false), { fill: 'var(--cesped)' })
  assert.deepEqual(franja(1, false), { fill: 'var(--cesped-claro)' })
})

test('el césped apagado pinta todas las franjas en --grada, sin verde', () => {
  for (let i = 0; i < 12; i += 1) {
    const { fill, opacity } = franja(i, true)
    assert.equal(fill, 'var(--grada)')
    assert.ok(opacity !== undefined && opacity >= 0.5 && opacity <= 0.6)
  }
})
