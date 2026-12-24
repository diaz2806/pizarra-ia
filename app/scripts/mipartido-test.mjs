// Prueba del aviso rápido de «Mi partido» (T1302).
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  comprobarAlineaciones,
  comprobarEventos,
  comprobarEventosWyscout,
  comprobarJugadoresWyscout,
  comprobarPartidoWyscout,
  MAX_BYTES,
} from '../src/paginas/MiPartido/comprobar.ts'

const evento = { id: 'a', type: { name: 'Pass' }, period: 1, minute: 3, team: { name: 'Spain' } }
const seleccion = { team_id: 1, team_name: 'Spain', lineup: [] }

test('unos eventos de StatsBomb no dan aviso', () => {
  assert.equal(comprobarEventos(JSON.stringify([evento, evento])), null)
})

test('unas alineaciones de StatsBomb no dan aviso', () => {
  assert.equal(comprobarAlineaciones(JSON.stringify([seleccion, seleccion])), null)
})

test('lo que no es JSON se avisa', () => {
  assert.match(comprobarEventos('esto no es json') ?? '', /JSON válido/)
})

test('un JSON que no es una lista se avisa', () => {
  assert.match(comprobarEventos('{"id": 1}') ?? '', /lista/)
})

test('una lista vacía se avisa', () => {
  assert.match(comprobarEventos('[]') ?? '', /vacía/)
})

test('si falta un campo clave, dice cuál', () => {
  const { period: _, ...sinPeriodo } = evento
  const aviso = comprobarEventos(JSON.stringify([evento, sinPeriodo]))
  assert.match(aviso ?? '', /elemento 2/)
  assert.match(aviso ?? '', /«period»/)
})

test('unos eventos en el sitio de las alineaciones se avisan', () => {
  assert.match(comprobarAlineaciones(JSON.stringify([evento])) ?? '', /«team_id»/)
})

test('un elemento que no es un objeto se avisa', () => {
  assert.match(comprobarEventos('[1, 2]') ?? '', /no es un objeto/)
})

test('un fichero de más de 20 MB se avisa sin leerlo', () => {
  assert.match(comprobarEventos('[]', MAX_BYTES + 1) ?? '', /20 MB/)
})

// T1402: Wyscout.
const eventoWyscout = { eventName: 'Pass', teamId: 1, matchPeriod: '1H' }

test('unos eventos, un partido y unos jugadores de Wyscout no dan aviso', () => {
  assert.equal(comprobarEventosWyscout(JSON.stringify([eventoWyscout])), null)
  assert.equal(comprobarPartidoWyscout(JSON.stringify({ teamsData: {} })), null)
  assert.equal(comprobarPartidoWyscout(JSON.stringify([{ teamsData: {} }])), null)
  assert.equal(comprobarJugadoresWyscout(JSON.stringify([{ wyId: 1 }])), null)
})

test('unos eventos de StatsBomb en el sitio de los de Wyscout se avisan, nombrando Wyscout', () => {
  const aviso = comprobarEventosWyscout(JSON.stringify([evento]))
  assert.match(aviso ?? '', /«eventName»/)
  assert.match(aviso ?? '', /Wyscout/)
})

test('un partido de Wyscout sin teamsData o que no es un objeto se avisa', () => {
  assert.match(comprobarPartidoWyscout('{"wyId": 1}') ?? '', /teamsData/)
  assert.match(comprobarPartidoWyscout('[1, 2]') ?? '', /un solo partido/)
  assert.match(comprobarPartidoWyscout('no es json') ?? '', /JSON válido/)
})

test('unos jugadores sin wyId se avisan', () => {
  assert.match(comprobarJugadoresWyscout('[{"id": 1}]') ?? '', /«wyId»/)
})
