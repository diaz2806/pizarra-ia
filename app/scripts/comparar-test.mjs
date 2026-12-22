// Prueba de la comparación de dos jugadores (T1004): el selector y las filas de cifras.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  agruparCandidatos,
  escribirCifra,
  filasComparacion,
  rutaComparar,
} from '../src/paginas/Comparar/lectura.ts'

const nodo = (jugador_id, jugador, dorsal) => ({ jugador_id, jugador, dorsal })
const partido = { local: 'Spain', visitante: 'England' }
const redes = {
  Spain: [nodo(6685, 'Oyarzabal', 21), nodo(4353, 'Laporte', 14), nodo(5721, 'Carvajal', 2)],
  England: [nodo(10955, 'Kane', 9), nodo(3205, 'Walker', 2)],
}

test('la ruta de la comparación lleva el partido y los dos jugadores', () => {
  assert.equal(rutaComparar(3943043, 6685, 10955), '/partido/3943043/comparar/6685/10955')
})

test('el selector agrupa por selección (local primero) y excluye al propio jugador', () => {
  const grupos = agruparCandidatos(partido, redes, [], 6685)
  assert.deepEqual(
    grupos.map((g) => g.seleccion),
    ['Spain', 'England'],
  )
  assert.deepEqual(
    grupos[0].jugadores.map((j) => j.jugador_id),
    [5721, 4353], // por dorsal: 2, 14
  )
  assert.deepEqual(
    grupos[1].jugadores.map((j) => j.jugador_id),
    [3205, 10955],
  )
  assert.ok(!grupos.flatMap((g) => g.jugadores).some((j) => j.jugador_id === 6685))
})

test('el ranking de xT completa la lista sin duplicar a nadie', () => {
  const xt = [
    { jugador_id: 316046, jugador: 'Yamal', seleccion: 'Spain', dorsal: 19 },
    { jugador_id: 4353, jugador: 'Laporte', seleccion: 'Spain', dorsal: 14 },
    { jugador_id: 22084, jugador: 'Saka', seleccion: 'England', dorsal: null },
  ]
  const grupos = agruparCandidatos(partido, redes, xt, 10955)
  assert.deepEqual(
    grupos[0].jugadores.map((j) => j.jugador_id),
    [5721, 4353, 316046, 6685],
  )
  // Sin dorsal, al final; y el propio jugador (Kane) no sale.
  assert.deepEqual(
    grupos[1].jugadores.map((j) => j.jugador_id),
    [3205, 22084],
  )
})

const jugador = (minutos, estadisticas, xt) => ({ minutos, estadisticas, xt })
const e = (extra = {}) => ({
  pases_completados: 30,
  tiros: 2,
  xg: 0.456,
  recuperaciones: 4,
  presiones: 9,
  faltas_cometidas: 1,
  ...extra,
})

test('las filas llevan las cifras tal cual vienen del endpoint', () => {
  const filas = filasComparacion(
    jugador(93, e(), { xt: 0.31, acciones: 12 }),
    jugador(45, e({ tiros: 0, xg: 0 }), { xt: 0.05, acciones: 3 }),
  )
  const por = Object.fromEntries(filas.map((f) => [f.nombre, f]))
  assert.equal(filas.length, 8)
  assert.equal(por.Minutos.a, 93)
  assert.equal(por.Minutos.b, 45)
  assert.equal(por.Tiros.b, 0) // un cero real sigue siendo cero
  assert.equal(por.xG.a, 0.456)
  assert.equal(por.xT.a, 0.31)
})

test('una cifra que falta es «—», no un cero', () => {
  const filas = filasComparacion(jugador(93, e(), null), jugador(45, e(), { xt: 0.05, acciones: 3 }))
  const xt = filas.find((f) => f.nombre === 'xT')
  assert.equal(xt.a, null)
  assert.equal(escribirCifra(xt.a, xt.decimales), '—')
  assert.equal(escribirCifra(xt.b, xt.decimales), '0,05')
  assert.equal(escribirCifra(0, 2), '0,00')
  assert.equal(escribirCifra(7, 0), '7')
})
