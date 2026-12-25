import type { XtDeSeleccion, XtZonas } from '../../api'
import type { Lados } from './lados'

/** Las zonas del campo (rejilla de 12 × 8, cada una de 10 × 10 sobre el campo de 120 × 80). */
const LADO = 10

/**
 * La capa «Amenaza»: las 96 zonas, con la opacidad proporcional al xT que generó la
 * selección desde cada una. El xT viene calculado de la API; aquí solo se escala a
 * valor / máximo para pintar (presentación, no una cifra). Sin animación.
 */
export default function Amenaza({
  datos,
  seleccion,
  lados,
}: {
  datos: XtZonas
  seleccion: string
  lados: Lados
}) {
  const propia: XtDeSeleccion | undefined = datos.selecciones.find((s) => s.seleccion === seleccion)
  const valores = new Map((propia?.zonas ?? []).map((z) => [`${z.columna}-${z.fila}`, z.xt]))
  const maximo = propia?.maximo ?? 0
  const color = lados.colorDe(seleccion)

  const zonas = []
  for (let columna = 0; columna < datos.columnas; columna += 1) {
    for (let fila = 0; fila < datos.filas; fila += 1) {
      const xt = valores.get(`${columna}-${fila}`) ?? 0
      // La visitante va invertida en el dibujo, no en los datos: se invierten las dos esquinas.
      const [x1, y1] = lados.punto(seleccion, columna * LADO, fila * LADO)
      const [x2, y2] = lados.punto(seleccion, (columna + 1) * LADO, (fila + 1) * LADO)
      zonas.push(
        <rect
          key={`${columna}-${fila}`}
          x={Math.min(x1, x2)}
          y={Math.min(y1, y2)}
          width={LADO}
          height={LADO}
          fill="var(--amarilla)"
          fillOpacity={maximo > 0 ? xt / maximo : 0}
          stroke={color}
          strokeOpacity={0.12}
          strokeWidth={0.15}
        >
          <title>{`xT generado desde esta zona: ${xt.toFixed(2).replace('.', ',')}`}</title>
        </rect>,
      )
    }
  }
  return <g data-capa="amenaza">{zonas}</g>
}
