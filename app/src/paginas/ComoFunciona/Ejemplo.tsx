// «Un ejemplo de verdad» (T2604): un caso de la final en cuatro pasos. Todo sale de los
// mocks generados por `scripts/generar_mocks.py` (alerta del replay y `ejemplo` de respuestas).
import { useEffect, useState } from 'react'

import type { Alerta, Respuesta } from '../../api'
import Camiseta, { type Agente } from '../../componentes/Camiseta/Camiseta'
import Hueco from '../../componentes/Hueco/Hueco'
import { tituloAlerta } from '../../componentes/Vestuario/titulo'
import { minutoDeJuego } from '../../replay/juego'
import estilos from './ComoFunciona.module.css'
import { useAlEntrar } from './useAlEntrar'

interface Ejemplo {
  pregunta: string
  herramienta: string
  respuesta: Respuesta
}

interface Caso {
  alerta: Alerta
  ejemplo: Ejemplo
}

interface Paso {
  numero: number
  agente?: Agente
  quien: string
  titulo: string
  cuerpo: string
  detalle?: string[]
  sello?: boolean
}

async function cargarCaso(): Promise<Caso> {
  // Un JSON pequeño con solo la alerta y el ejemplo, generado por `generar_mocks.py`.
  const { default: caso } = await import('../../mocks/datos/ejemplo-como-funciona.json')
  return caso as unknown as Caso
}

function pasosDe({ alerta, ejemplo }: Caso): Paso[] {
  const { pregunta, herramienta, respuesta } = ejemplo
  const marcas = respuesta.veredicto.cifras_respaldadas.map((c) => `${c.cifra} ← ${c.fuente.tabla}`)
  return [
    {
      numero: 1,
      agente: 'observador',
      quien: 'Observador',
      titulo: 'Lanza una alerta',
      // El título que ve quien mira el replay, en español y con coma, no el texto interno.
      cuerpo: tituloAlerta(alerta),
      detalle: [`Minuto ${minutoDeJuego({ ...alerta, periodo: alerta.periodo ?? 1 })} · Observador`],
    },
    {
      numero: 2,
      quien: 'Alguien del chat',
      titulo: 'Pregunta',
      cuerpo: `«${pregunta}»`,
    },
    {
      numero: 3,
      agente: 'analista',
      quien: 'Analista',
      titulo: 'Llama a sus herramientas',
      cuerpo: respuesta.texto,
      detalle: [`${herramienta}(…)`, ...respuesta.fuentes.map((f) => `Consulta ${f.tabla}`)],
    },
    {
      numero: 4,
      agente: 'critico',
      quien: 'Crítico',
      titulo: 'Marca cada cifra',
      cuerpo: `Veredicto: ${respuesta.verificada ? 'verificado' : 'sin verificar'}`,
      detalle: marcas,
      sello: respuesta.verificada,
    },
  ]
}

export default function EjemploDeVerdad() {
  const [ref, visible] = useAlEntrar<HTMLDivElement>()
  const [caso, setCaso] = useState<Caso>()
  const [fallo, setFallo] = useState(false)

  useEffect(() => {
    let vigente = true
    cargarCaso().then(
      (c) => {
        if (vigente) setCaso(c)
      },
      () => {
        if (vigente) setFallo(true)
      },
    )
    return () => {
      vigente = false
    }
  }, [])

  // El contenedor con el `ref` existe desde el primer render: el observador se engancha a él.
  if (fallo || !caso)
    return (
      <div ref={ref}>
        <Hueco texto={fallo ? 'No se pudo cargar el ejemplo.' : 'Cargando el ejemplo de la final…'} />
      </div>
    )

  const pasos = pasosDe(caso)
  return (
    <div ref={ref}>
    <ol className={`${estilos.pasos} ${visible ? estilos.dentro : ''}`}>
      {pasos.map((paso, i) => (
        <li
          key={paso.numero}
          className={`${estilos.paso} ${paso.sello ? estilos.pasoSello : ''}`}
          style={{ transitionDelay: `${i * 0.3}s` }}
        >
          <div className={estilos.pasoCabecera}>
            {paso.agente && <Camiseta agente={paso.agente} tamano={28} />}
            <div>
              <span className={estilos.pasoQuien}>
                {paso.numero} · {paso.quien}
              </span>
              <h3>{paso.titulo}</h3>
            </div>
          </div>
          <p>{paso.cuerpo}</p>
          {paso.detalle && (
            <ul className={estilos.pasoDetalle}>
              {paso.detalle.map((d) => (
                <li key={d}>{d}</li>
              ))}
            </ul>
          )}
          {i < pasos.length - 1 && (
            <span className={estilos.pasoFlecha} aria-hidden="true">
              →
            </span>
          )}
        </li>
      ))}
    </ol>
    </div>
  )
}
