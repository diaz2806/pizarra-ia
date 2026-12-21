// Prueba de las funciones puras del balón (T803): posición interpolada, estela y apellido.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { apellido, duracionEstela, estela, MAX_VIAJE, posicionBalon } from '../src/replay/balon.ts'

const ev = (t, tipo, seleccion, jugador, x, y, fin_x = null, fin_y = null) => ({
  t,
  tipo,
  seleccion,
  jugador,
  x,
  y,
  fin_x,
  fin_y,
})
// La local ataca hacia x = 120; la visitante se dibuja invertida, como `lados.punto`.
const proyectar = (seleccion, x, y) => (seleccion === 'B' ? [120 - x, 80 - y] : [x, y])

const jugadas = [
  ev(0, 'Half Start', 'A', null, null, null),
  ev(10, 'Pass', 'A', 'Mikel Oyarzabal Ugarte', 40, 40, 60, 30),
  ev(12, 'Ball Receipt', 'A', 'Fabián Ruiz Peña', 60, 30), // no mueve el balón
  ev(14, 'Carry', 'A', 'Fabián Ruiz Peña', 60, 30, 70, 30),
  ev(30, 'Pass', 'B', 'Harry Kane', 20, 10, 40, 10),
]

test('antes del primer pase o conducción no hay balón', () => {
  assert.equal(posicionBalon(jugadas, 5, proyectar), undefined)
  assert.equal(posicionBalon([], 5, proyectar), undefined)
})

test('el balón se interpola entre el origen y el destino hasta el evento siguiente', () => {
  // El pase sale en t = 10; el siguiente que mueve el balón es la conducción en t = 14, pero
  // el viaje dura como mucho MAX_VIAJE (3 s): a 1,5 s va por la mitad.
  assert.deepEqual(posicionBalon(jugadas, 10, proyectar), {
    x: 40,
    y: 40,
    seleccion: 'A',
    jugador: 'Mikel Oyarzabal Ugarte',
  })
  const mitad = posicionBalon(jugadas, 11.5, proyectar)
  assert.equal(mitad?.x, 50)
  assert.equal(mitad?.y, 35)
  // En t = 14 empieza la conducción, desde donde acabó el pase.
  const conduccion = posicionBalon(jugadas, 14, proyectar)
  assert.deepEqual([conduccion?.x, conduccion?.y, conduccion?.jugador], [60, 30, 'Fabián Ruiz Peña'])
})

test('el viaje no dura más que MAX_VIAJE: después el balón espera quieto en el destino', () => {
  // La conducción (t = 14) y el siguiente evento (t = 30) están a 16 s: llega en MAX_VIAJE s.
  const llegado = posicionBalon(jugadas, 14 + MAX_VIAJE, proyectar)
  assert.deepEqual([llegado?.x, llegado?.y], [70, 30])
  const esperando = posicionBalon(jugadas, 25, proyectar)
  assert.deepEqual([esperando?.x, esperando?.y], [70, 30])
})

test('la visitante se dibuja invertida y el último evento llega a su destino', () => {
  const salida = posicionBalon(jugadas, 30, proyectar)
  assert.deepEqual([salida?.x, salida?.y, salida?.seleccion], [100, 70, 'B'])
  const fin = posicionBalon(jugadas, 100, proyectar)
  assert.deepEqual([fin?.x, fin?.y], [80, 70])
})

test('los eventos sin coordenadas no mueven el balón', () => {
  const sinCoordenadas = [ev(3, 'Pass', 'A', 'X', null, null, null, null), ev(5, 'Pass', 'A', 'Y', 10, 10, 20, 10)]
  assert.equal(posicionBalon(sinCoordenadas, 4, proyectar), undefined)
  assert.equal(posicionBalon(sinCoordenadas, 5, proyectar)?.jugador, 'Y')
})

test('la estela son las últimas posiciones, de la más vieja a la más nueva, sin repetir', () => {
  const linea = estela(jugadas, 11.5, 2, proyectar, 5)
  assert.deepEqual(linea.at(-1), [50, 35])
  assert.ok(linea.length >= 2)
  for (let i = 1; i < linea.length; i += 1) assert.ok(linea[i][0] > linea[i - 1][0])
  // Con el balón quieto, un solo punto; sin balón aún, ninguno.
  assert.equal(estela(jugadas, 25, 2, proyectar).length, 1)
  assert.deepEqual(estela(jugadas, 5, 2, proyectar), [])
})

test('la estela dura 2 s a ×1 y crece con la velocidad', () => {
  assert.equal(duracionEstela(1), 2)
  assert.equal(duracionEstela(10), 5)
  assert.equal(duracionEstela(30), 15)
})

test('el apellido sale del nombre completo', () => {
  assert.equal(apellido('Harry Kane'), 'Kane')
  assert.equal(apellido('Jude Bellingham'), 'Bellingham')
  assert.equal(apellido('Mikel Oyarzabal Ugarte'), 'Oyarzabal')
  assert.equal(apellido('Álvaro Borja Morata Martín'), 'Morata')
  assert.equal(apellido('Robin Aime Robert Le Normand'), 'Le Normand')
  assert.equal(apellido('Pedri'), 'Pedri')
})
