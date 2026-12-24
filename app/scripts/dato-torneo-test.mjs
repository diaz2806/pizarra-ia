// Prueba de los cuatro datos del torneo de Inicio: se eligen y se formatean tal cual vienen de Gold.
// Se lanza con `npm --prefix app test`.
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { datosDelTorneo } from '../src/paginas/Inicio/datosTorneo.ts'

const fuenteR = { tabla: 'gold.metrica_partido', filtros: {} }
const fuenteG = { tabla: 'gold.evento', filtros: {} }
const nombres = { seleccion: (s) => s.toUpperCase(), jugador: (g) => g.apodo ?? g.jugador }
const fila = (seleccion, goles, xg, pase) => ({
  seleccion_id: 1,
  seleccion,
  partidos: 2,
  goles,
  xg_por_partido: xg,
  tiros_por_partido: 10,
  ppda: 8,
  field_tilt: 50,
  acierto_pase: pase,
})
const ranking = {
  datos: [fila('Spain', 5, 1.8, 88.25), fila('England', 3, 2.1, null), fila('Italy', 4, null, 90.4)],
  fuente: fuenteR,
}
const goleadores = {
  datos: [
    { jugador_id: 1, jugador: 'Mikel Oyarzabal', apodo: null, seleccion: 'Spain', goles: 1, xg: 0.4, tiros: 2, dorsal: 21, seleccion_id: 1 },
    { jugador_id: 2, jugador: 'Harry Kane', apodo: 'Kane', seleccion: 'England', goles: 3, xg: 2, tiros: 9, dorsal: 9, seleccion_id: 2 },
  ],
  fuente: fuenteG,
}

test('salen los cuatro datos, en orden, con su fuente y su enlace', () => {
  const datos = datosDelTorneo(ranking, goleadores, nombres)
  assert.deepEqual(datos.map((d) => d.clave), ['goleador', 'goles', 'xg', 'pase'])
  assert.equal(datos[0].quien, 'Kane')
  assert.equal(datos[0].cifra, '3 goles')
  assert.equal(datos[0].fuente, fuenteG)
  assert.equal(datos[1].quien, 'SPAIN')
  assert.equal(datos[1].enlace, '/seleccion/Spain')
  assert.equal(datos[2].quien, 'ENGLAND')
  assert.equal(datos[2].cifra, '2,10 xG')
  assert.equal(datos[3].quien, 'ITALY')
  assert.equal(datos[3].cifra, '90,4 %')
  assert.equal(datos[3].fuente, fuenteR)
})

test('sin goleadores o sin ranking salen solo los que hay', () => {
  assert.deepEqual(datosDelTorneo(ranking, undefined, nombres).map((d) => d.clave), ['goles', 'xg', 'pase'])
  assert.deepEqual(datosDelTorneo(undefined, goleadores, nombres).map((d) => d.clave), ['goleador'])
  assert.deepEqual(datosDelTorneo({ datos: [], fuente: fuenteR }, { datos: [], fuente: fuenteG }, nombres), [])
})

test('las medias sin valor no cuentan, y un gol va en singular', () => {
  const solo = { datos: [fila('Spain', 1, null, null)], fuente: fuenteR }
  assert.deepEqual(datosDelTorneo(solo, undefined, nombres).map((d) => d.clave), ['goles'])
  assert.equal(datosDelTorneo(solo, undefined, nombres)[0].cifra, '1 gol')
})
