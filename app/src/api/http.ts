import type { ClienteApi } from './tipos'

export function clienteHttp(base: string): ClienteApi {
  const url = (ruta: string) => `${base.replace(/\/$/, '')}/api/partidos${ruta}`

  async function pedir(ruta: string, cuerpo?: unknown): Promise<Response> {
    const respuesta = await fetch(
      url(ruta),
      cuerpo === undefined
        ? undefined
        : {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(cuerpo),
          },
    )
    if (!respuesta.ok) throw new Error(`La API ha respondido ${respuesta.status}`)
    return respuesta
  }

  async function pedirSeleccion(seleccion: string, recurso: string): Promise<Response | null> {
    const respuesta = await fetch(
      `${base.replace(/\/$/, '')}/api/selecciones/${encodeURIComponent(seleccion)}/${recurso}`,
    )
    if (respuesta.status === 404) return null
    if (!respuesta.ok) throw new Error(`La API ha respondido ${respuesta.status}`)
    return respuesta
  }

  const json = async <T>(ruta: string, cuerpo?: unknown): Promise<T> =>
    (await pedir(ruta, cuerpo)).json() as Promise<T>

  return {
    partidos: () => json(''),
    partido: (id) => json(`/${id}`),
    metricas: (id) => json(`/${id}/metricas`),
    redPases: (id, seleccion) => json(`/${id}/red-pases/${encodeURIComponent(seleccion)}`),
    replay(id, { velocidad = 30, desde = 0 }, { alEvento, alAlerta, alCerrar }) {
      const flujo = new EventSource(url(`/${id}/replay?velocidad=${velocidad}&desde=${desde}`))
      const evento = (mensaje: MessageEvent<string>) => alEvento(JSON.parse(mensaje.data))
      flujo.addEventListener('message', evento)
      flujo.addEventListener('evento', evento)
      flujo.addEventListener('alerta', (mensaje: MessageEvent<string>) =>
        alAlerta(JSON.parse(mensaje.data)),
      )
      // Al cerrarse el flujo, EventSource reconectaría y repetiría el partido.
      const terminar = (completo: boolean) => {
        flujo.close()
        alCerrar?.(completo)
      }
      flujo.addEventListener('fin', () => terminar(true))
      flujo.onerror = () => terminar(false)
      return () => flujo.close()
    },
    explicar: (id, alerta) => json(`/${id}/explicar`, alerta),
    preguntar: (id, pregunta) => json(`/${id}/pregunta`, { texto: pregunta }),
    informe: async (id) => (await pedir(`/${id}/informe`)).text(),
    // 404 = aún no hay datos de esa selección: la pantalla lo enseña como vacío.
    informeSeleccion: async (seleccion) =>
      (await pedirSeleccion(seleccion, 'informe'))?.text() ?? '',
    prepararRival: async (seleccion) => (await pedirSeleccion(seleccion, 'rival'))?.text() ?? '',
    estilo: async (seleccion) => (await pedirSeleccion(seleccion, 'estilo'))?.json() ?? null,
  }
}
