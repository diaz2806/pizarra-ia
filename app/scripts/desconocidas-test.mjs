// Pruebas de los equipos que no están en `estilos/selecciones` (T1303): siglas y colores.
// Se lanza con `npm --prefix app run test` (Node lee el .ts quitando los tipos).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  COLOR_LOCAL_POR_DEFECTO,
  COLOR_VISITANTE_POR_DEFECTO,
  coloresPartido,
  nombreSeleccion,
  sigla,
  siglaDeNombre,
} from '../src/estilos/selecciones.ts'

test('un nombre de varias palabras da sus iniciales', () => {
  assert.equal(siglaDeNombre('Real Madrid'), 'RM')
  assert.equal(siglaDeNombre('Deportivo Aurora Club'), 'DAC')
  assert.equal(siglaDeNombre('Racing de Santander FC Femenino'), 'RDS')
})

test('un nombre de una palabra da sus tres primeras letras, sin acentos', () => {
  assert.equal(siglaDeNombre('Boca'), 'BOC')
  assert.equal(siglaDeNombre('Ñublense'), 'NUB')
  assert.equal(siglaDeNombre('Ñ'), 'N')
})

test('un nombre sin letras no rompe nada', () => {
  assert.equal(siglaDeNombre(''), '?')
  assert.equal(siglaDeNombre('  '), '?')
  assert.equal(siglaDeNombre('---'), '?')
})

test('una selección de la Euro conserva su sigla y su nombre', () => {
  assert.equal(sigla('Spain'), 'ESP')
  assert.equal(nombreSeleccion('Spain'), 'España')
})

test('un equipo desconocido usa sus siglas y su nombre tal cual', () => {
  assert.equal(sigla('Argentina Juniors'), 'AJ')
  assert.equal(nombreSeleccion('Argentina Juniors'), 'Argentina Juniors')
})

test('dos equipos desconocidos tienen colores distintos, uno por lado', () => {
  const [local, visitante] = coloresPartido('Deportivo Aurora', 'Racing Marea')
  assert.equal(local, COLOR_LOCAL_POR_DEFECTO)
  assert.equal(visitante, COLOR_VISITANTE_POR_DEFECTO)
  assert.notEqual(local, visitante)
})

test('con un solo equipo conocido, el otro toma el color por defecto de su lado', () => {
  const [local, visitante] = coloresPartido('Spain', 'Racing Marea')
  assert.notEqual(local, visitante)
  assert.equal(visitante, COLOR_VISITANTE_POR_DEFECTO)
  const [otroLocal, otroVisitante] = coloresPartido('Club Aurora', 'Germany')
  assert.equal(otroLocal, COLOR_LOCAL_POR_DEFECTO)
  assert.notEqual(otroLocal, otroVisitante)
})

test('los colores por defecto no son variables ni se confunden con el gris', () => {
  for (const color of [COLOR_LOCAL_POR_DEFECTO, COLOR_VISITANTE_POR_DEFECTO]) {
    assert.match(color, /^#[0-9A-F]{6}$/)
  }
})
