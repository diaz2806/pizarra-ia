// Prueba de las funciones puras del cuadro (camino del campeón e iluminado).
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { montarCuadro, campeona, caminoDe, caminoHasta, goleadores } from '../src/paginas/Inicio/cuadro.ts'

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
const cuadro = montarCuadro(partidos)

test('la campeona es la ganadora de la final', () => {
  assert.equal(campeona(cuadro), 'A')
  assert.equal(campeona(montarCuadro([])), undefined)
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
