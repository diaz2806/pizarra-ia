// Prueba de la lógica del modo televisión (T1003): teclas y temporizadores.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { mock, test } from 'node:test'

import {
  OCULTAR_CONTROLES_MS,
  ROTULO_MS,
  teclaDeModoTele,
  temporizador,
} from '../src/componentes/ModoTele/logica.ts'

const enCampo = { closest: (selector) => (selector.includes('input') ? {} : null) }
const enBoton = { closest: () => null }

test('los plazos son los del encargo: controles 3 s, rótulo 6 s', () => {
  assert.equal(OCULTAR_CONTROLES_MS, 3000)
  assert.equal(ROTULO_MS, 6000)
})

test('F alterna el modo, en mayúscula o minúscula', () => {
  assert.equal(teclaDeModoTele({ key: 'f', target: enBoton }, false), 'alternar')
  assert.equal(teclaDeModoTele({ key: 'F', target: enBoton }, true), 'alternar')
})

test('Esc sale solo si el modo está activo', () => {
  assert.equal(teclaDeModoTele({ key: 'Escape', target: enBoton }, true), 'salir')
  assert.equal(teclaDeModoTele({ key: 'Escape', target: enBoton }, false), null)
})

test('F no actúa en un campo de texto ni con modificadores', () => {
  assert.equal(teclaDeModoTele({ key: 'f', target: enCampo }, false), null)
  for (const modificador of ['altKey', 'ctrlKey', 'metaKey']) {
    assert.equal(teclaDeModoTele({ key: 'f', [modificador]: true, target: enBoton }, false), null)
  }
})

test('otras teclas no hacen nada', () => {
  assert.equal(teclaDeModoTele({ key: ' ', target: enBoton }, true), null)
  assert.equal(teclaDeModoTele({ key: 'g', target: enBoton }, true), null)
})

test('los controles se esconden a los 3 s y moverse reinicia la cuenta', () => {
  mock.timers.enable({ apis: ['setTimeout'] })
  try {
    let escondidos = 0
    const reloj = temporizador(OCULTAR_CONTROLES_MS, () => (escondidos += 1))
    reloj.reiniciar()
    mock.timers.tick(2999)
    assert.equal(escondidos, 0)
    reloj.reiniciar() // se mueve el ratón
    mock.timers.tick(2999)
    assert.equal(escondidos, 0)
    mock.timers.tick(1)
    assert.equal(escondidos, 1)
    mock.timers.tick(10_000)
    assert.equal(escondidos, 1, 'avisa una sola vez')
  } finally {
    mock.timers.reset()
  }
})

test('el rótulo se retira a los 6 s y una alerta nueva reinicia los 6 s', () => {
  mock.timers.enable({ apis: ['setTimeout'] })
  try {
    let retirado = 0
    const rotulo = temporizador(ROTULO_MS, () => (retirado += 1))
    rotulo.reiniciar()
    mock.timers.tick(5000)
    rotulo.reiniciar() // llega otra alerta
    mock.timers.tick(5999)
    assert.equal(retirado, 0)
    mock.timers.tick(1)
    assert.equal(retirado, 1)
  } finally {
    mock.timers.reset()
  }
})

test('cancelar evita el aviso (al salir del modo)', () => {
  mock.timers.enable({ apis: ['setTimeout'] })
  try {
    let avisos = 0
    const reloj = temporizador(ROTULO_MS, () => (avisos += 1))
    reloj.reiniciar()
    reloj.cancelar()
    mock.timers.tick(ROTULO_MS * 2)
    assert.equal(avisos, 0)
  } finally {
    mock.timers.reset()
  }
})
