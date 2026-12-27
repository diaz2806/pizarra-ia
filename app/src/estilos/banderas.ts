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

/** Estrella de cinco puntas de radio `r` centrada en (`x`, `y`). */
const estrella = (x: number, y: number, r: number) => {
  const puntos = [0, 1, 2, 3, 4].map((i) => {
    const angulo = -Math.PI / 2 + (i * 4 * Math.PI) / 5
    return `${(x + r * Math.cos(angulo)).toFixed(2)} ${(y + r * Math.sin(angulo)).toFixed(2)}`
  })
  return `M${puntos.join('L')}z`
}

/** Franjas horizontales de alto desigual: `[color, alto]`, de arriba abajo, sobre 20 de alto. */
const franjas = (...partes: [string, number][]): Trazo[] => {
  let y = 0
  return partes.map(([color, alto]) => {
    const trazo: Trazo = [rect(0, y, 30, alto), color]
    y += alto
    return trazo
  })
}

/** Banderas de la Copa América 2024 (ADR 0016), igual de simplificadas que las de la Euro. */
const COPA_AMERICA: Record<string, Trazo[]> = {
  Argentina: [...horizontales('#74ACDF', BLANCO, '#74ACDF'), [circulo(15, 10, 2.2), '#F6B40E']],
  Peru: verticales('#D91023', BLANCO, '#D91023'),
  Chile: [
    ...horizontales(BLANCO, '#D52B1E'),
    [rect(0, 0, 10, 10), '#0039A6'],
    [estrella(5, 5, 3), BLANCO],
  ],
  Canada: [
    fondo(BLANCO),
    [rect(0, 0, 7.5, 20) + rect(22.5, 0, 7.5, 20), '#D52B1E'],
    ['M15 4l1.6 3.4 2.4-1-1 4.2 2.6-.6-2.6 3 .4 1.2-3.4-.8V17h-1v-3.6l-3.4.8.4-1.2-2.6-3 2.6.6-1-4.2 2.4 1z', '#D52B1E'],
  ],
  Mexico: [...verticales('#006847', BLANCO, '#CE1126'), [circulo(15, 10, 2.4), '#8C6A3F']],
  Ecuador: [...franjas(['#FFD100', 10], ['#0033A0', 5], ['#EF3340', 5]), [circulo(15, 10, 2.4), '#8C6A3F']],
  Venezuela: [
    ...horizontales('#FFCC00', '#00247D', '#CF142B'),
    [[8, 11, 15, 19, 22].map((x, i) => circulo(x, 8.4 + Math.abs(i - 2) * 0.6, 0.7)).join(''), BLANCO],
  ],
  Jamaica: [
    fondo('#000000'),
    ['M0 0h30L15 10zM0 20h30L15 10z', '#009B3A'],
    ['M0 0h3l27 18v2h-3L0 2zM30 0v2L3 20H0v-2L27 0z', '#FED100'],
  ],
  'United States': [
    ...Array.from({ length: 7 }, (_, i): Trazo => [rect(0, (20 / 7) * i, 30, 20 / 7), i % 2 ? BLANCO : '#B22234']),
    [rect(0, 0, 13, 10.8), '#3C3B6E'],
    [[3, 6.5, 10].flatMap((x) => [2.6, 5.4, 8.2].map((y) => circulo(x, y, 0.55))).join(''), BLANCO],
  ],
  Uruguay: [
    ...Array.from({ length: 9 }, (_, i): Trazo => [rect(0, (20 / 9) * i, 30, 20 / 9), i % 2 ? '#0038A8' : BLANCO]),
    [rect(0, 0, 11, 10), BLANCO],
    [circulo(5.5, 5, 2.4), '#FCD116'],
  ],
  Panama: [
    fondo(BLANCO),
    [rect(15, 0, 15, 10), '#DA121A'],
    [rect(0, 10, 15, 10), '#072357'],
    [estrella(7.5, 5, 3), '#072357'],
    [estrella(22.5, 15, 3), '#DA121A'],
  ],
  Bolivia: horizontales('#D52B1E', '#F9E300', '#007934'),
  Brazil: [fondo('#009C3B'), ['M15 2L28 10 15 18 2 10z', '#FFDF00'], [circulo(15, 10, 4), '#002776']],
  Colombia: franjas(['#FCD116', 10], ['#003893', 5], ['#CE1126', 5]),
  Paraguay: horizontales('#D52B1E', BLANCO, '#0038A8'),
  'Costa Rica': franjas(['#002B7F', 3.3], [BLANCO, 3.3], ['#CE1126', 6.8], [BLANCO, 3.3], ['#002B7F', 3.3]),
}

export const BANDERAS: Record<string, Trazo[]> = {
  ...COPA_AMERICA,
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
