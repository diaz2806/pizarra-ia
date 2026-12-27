// Prueba de las funciones puras del cuadro (camino del campeón e iluminado).
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { montarCuadro, campeona, caminoDe, caminoHasta, goleadores } from '../src/paginas/Inicio/cuadro.ts'
import { COPA_AMERICA_2024, EURO_2024, enDatos, torneoDeOrigen } from '../src/torneos.ts'

let id = 0
const p = (fase, local, visitante, gl, gv) => ({
  id: ++id,
  fecha: '2024-07-01',
  fase,
  local,
  visitante,
  goles_local: gl,
  goles_visitante: gv,
})
// Ocho selecciones: A gana todo; C pasa a los penaltis en cuartos.
const partidos = [
  p('Quarter-finals', 'A', 'B', 2, 0), // 1
  p('Quarter-finals', 'C', 'D', 1, 1), // 2
  p('Semi-finals', 'A', 'C', 1, 0), // 3
  p('Final', 'A', 'E', 2, 1), // 4
  p('Semi-finals', 'E', 'F', 1, 0), // 5
  p('Quarter-finals', 'E', 'G', 3, 0), // 6
  p('Quarter-finals', 'F', 'H', 1, 0), // 7
]
const cuadro = montarCuadro(partidos, EURO_2024.rondas)

test('la campeona es la ganadora de la final', () => {
  assert.equal(campeona(cuadro), 'A')
  assert.equal(campeona(montarCuadro([], EURO_2024.rondas)), undefined)
})

test('la Copa América tiene cuartos, semifinales y final, y el tercer puesto va aparte (ADR 0016)', () => {
  const copa = montarCuadro(
    [
      p('Quarter-finals', 'A', 'B', 1, 0),
      p('Quarter-finals', 'C', 'D', 0, 1),
      p('Semi-finals', 'A', 'D', 2, 0),
      p('3rd Place Final', 'B', 'C', 2, 2),
      p('Final', 'A', 'E', 1, 0),
    ],
    COPA_AMERICA_2024.rondas,
  )
  assert.equal(copa.length, 3)
  assert.deepEqual(
    copa.map((ronda) => ronda.length),
    [2, 1, 1],
  )
  // El partido por el tercer puesto no entra en el cuadro ni en el camino de la campeona.
  assert.equal(copa.flat().some(({ partido }) => partido.fase === '3rd Place Final'), false)
  assert.equal(campeona(copa), 'A')
  assert.equal(COPA_AMERICA_2024.tercerPuesto, '3rd Place Final')
  assert.deepEqual(COPA_AMERICA_2024.grupos, ['A', 'B', 'C', 'D'])
})

test('el torneo sale de su origen y, sin origen o con uno desconocido, es la Euro', () => {
  assert.equal(torneoDeOrigen('copa_america2024'), COPA_AMERICA_2024)
  assert.equal(torneoDeOrigen(null), EURO_2024)
  assert.equal(torneoDeOrigen('mundial1966'), EURO_2024)
  assert.equal(enDatos(EURO_2024), 'La Euro en datos')
  assert.equal(enDatos(COPA_AMERICA_2024), 'La Copa América en datos')
})

test('el camino de una selección llega hasta la ronda pedida', () => {
  assert.deepEqual([...caminoDe(cuadro, 'A')].sort(), [1, 3, 4])
  assert.deepEqual([...caminoDe(cuadro, 'A', 1)].sort(), [1])
})

test('al pasar por un partido se iluminan los caminos de sus dos selecciones hasta él', () => {
  assert.deepEqual([...caminoHasta(cuadro, 3)].sort(), [1, 2, 3])
  assert.deepEqual([...caminoHasta(cuadro, 4)].sort(), [1, 3, 4, 5, 6])
  assert.equal(caminoHasta(cuadro, 999).size, 0)
})

test('los goleadores salen por minuto y sin la tanda de penaltis', () => {
  const tiro = (jugador, minuto, es_gol, periodo = 1) => ({ seleccion: 'A', jugador, minuto, es_gol, periodo })
  assert.deepEqual(
    goleadores([tiro('Y', 70, true, 2), tiro('X', 20, true), tiro('Q', 46, true), tiro('Z', 30, false), tiro('P', 120, true, 5)]),
    [
      { seleccion: 'A', jugador: 'X', apodo: null, minuto: 20, periodo: 1 },
      { seleccion: 'A', jugador: 'Q', apodo: null, minuto: 46, periodo: 1 },
      { seleccion: 'A', jugador: 'Y', apodo: null, minuto: 70, periodo: 2 },
    ],
  )
})
