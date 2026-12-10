/**
 * Banderas simplificadas (sin escudos detallados) sobre un lienzo de 30 × 20.
 * La clave es el nombre de la selección en Gold. Cada trazo es [camino SVG, color].
 */
export type Trazo = [d: string, color: string]

const rect = (x: number, y: number, ancho: number, alto: number) =>
  `M${x} ${y}h${ancho}v${alto}h${-ancho}z`

const circulo = (x: number, y: number, radio: number) =>
  `M${x - radio} ${y}a${radio} ${radio} 0 1 0 ${2 * radio} 0a${radio} ${radio} 0 1 0 ${-2 * radio} 0z`

const fondo = (color: string): Trazo => [rect(0, 0, 30, 20), color]

const horizontales = (...colores: string[]): Trazo[] =>
  colores.map((color, i) => [rect(0, (20 / colores.length) * i, 30, 20 / colores.length), color])

const verticales = (...colores: string[]): Trazo[] =>
  colores.map((color, i) => [rect((30 / colores.length) * i, 0, 30 / colores.length, 20), color])

const escudo = (color: string): Trazo => ['M7 6h7v5q0 3-3.5 4.5Q7 14 7 11z', color]

const BLANCO = '#FFFFFF'

export const BANDERAS: Record<string, Trazo[]> = {
  Germany: horizontales('#000000', '#DD0000', '#FFCE00'),
  Scotland: [fondo('#005EB8'), ['M0 0h3.5L30 17.7V20h-3.5L0 2.3zM30 0v2.3L3.5 20H0v-2.3L26.5 0z', BLANCO]],
  Hungary: horizontales('#CE2939', BLANCO, '#477050'),
  Switzerland: [fondo('#DA291C'), [rect(13, 4, 4, 12), BLANCO], [rect(9, 8, 12, 4), BLANCO]],
  Spain: [fondo('#AA151B'), [rect(0, 5, 30, 10), '#F1BF00']],
  Croatia: [
    ...horizontales('#FF0000', BLANCO, '#171796'),
    [rect(11, 5, 8, 9), BLANCO],
    [rect(11, 5, 2.7, 3) + rect(16.3, 5, 2.7, 3) + rect(13.7, 8, 2.6, 3), '#FF0000'],
    [rect(11, 11, 2.7, 3) + rect(16.3, 11, 2.7, 3), '#FF0000'],
  ],
  Italy: verticales('#009246', BLANCO, '#CE2B37'),
  Albania: [fondo('#E41E20'), ['M15 4l2 3 5-2-3 5 3 4-5-1-2 3-2-3-5 1 3-4-3-5 5 2z', '#000000']],
  Slovenia: [...horizontales(BLANCO, '#005DA4', '#ED1C24'), escudo('#005DA4')],
  Denmark: [fondo('#C8102E'), [rect(9, 0, 4, 20), BLANCO], [rect(0, 8, 30, 4), BLANCO]],
  Serbia: [...horizontales('#C6363C', '#0C4076', BLANCO), escudo('#C6363C')],
  England: [fondo(BLANCO), [rect(12.5, 0, 5, 20), '#CE1124'], [rect(0, 7.5, 30, 5), '#CE1124']],
  Poland: horizontales(BLANCO, '#DC143C'),
  Netherlands: horizontales('#AE1C28', BLANCO, '#21468B'),
  Austria: horizontales('#ED2939', BLANCO, '#ED2939'),
  France: verticales('#0055A4', BLANCO, '#EF4135'),
  Belgium: verticales('#000000', '#FDDA24', '#EF3340'),
  Slovakia: [...horizontales(BLANCO, '#0B4EA2', '#EE1C25'), escudo('#EE1C25')],
  Romania: verticales('#002B7F', '#FCD116', '#CE1126'),
  Ukraine: horizontales('#0057B7', '#FFD700'),
  Turkey: [
    fondo('#E30A17'),
    [circulo(11, 10, 5), BLANCO],
    [circulo(12.3, 10, 4), '#E30A17'],
    ['M16 10l6-2-3.7 5V7l3.7 5z', BLANCO],
  ],
  Georgia: [
    fondo(BLANCO),
    [rect(13, 0, 4, 20), '#FF0000'],
    [rect(0, 8, 30, 4), '#FF0000'],
    [[5.5, 21.5].map((x) => rect(x, 2, 2, 5) + rect(x, 13, 2, 5)).join(''), '#FF0000'],
    [[4, 20].map((x) => rect(x, 3.5, 5, 2) + rect(x, 14.5, 5, 2)).join(''), '#FF0000'],
  ],
  Portugal: [fondo('#DA291C'), [rect(0, 0, 12, 20), '#046A38'], [circulo(12, 10, 4), '#FFE900']],
  'Czech Republic': [...horizontales(BLANCO, '#D7141A'), ['M0 0l15 10L0 20z', '#11457E']],
}
