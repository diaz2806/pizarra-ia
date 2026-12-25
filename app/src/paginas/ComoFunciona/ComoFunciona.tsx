// «Cómo funciona» (T1101): la arquitectura contada en cuatro diagramas SVG propios.
import { useEffect, useState, type ReactNode } from 'react'

import { Link } from 'react-router-dom'

import { api, type Respuesta } from '../../api'
import Camiseta, { type Agente } from '../../componentes/Camiseta/Camiseta'
import Hueco from '../../componentes/Hueco/Hueco'
import { useConsulta } from '../../useConsulta'
import { useTituloPagina } from '../../useTituloPagina'
import estilos from './ComoFunciona.module.css'
import EjemploDeVerdad from './Ejemplo'
import Flujo, { type Nodo } from './Flujo'
import { sinMovimiento, useAlEntrar } from './useAlEntrar'

const URL_ADR = 'https://github.com/diaz2806/pizarra-ia/blob/main/docs/adr/'

const ADR = {
  '0001': ['Datos de StatsBomb de la Euro 2024', '0001-datos-statsbomb-euro-2024.md'],
  '0002': ['Modelo Gold', '0002-modelo-gold.md'],
  '0003': ['Reglas del Observador', '0003-reglas-del-observador.md'],
  '0004': ['LLM local con Ollama', '0004-llm-local-con-ollama.md'],
  '0005': ['API y frontend', '0005-api-y-frontend.md'],
  '0006': ['xT entrenado con Wyscout', '0006-xt-entrenado-con-wyscout.md'],
  '0007': ['RAG con pgvector', '0007-rag-con-pgvector.md'],
} as const

type NumeroAdr = keyof typeof ADR

/** El ejemplo de `respuestas.json`, generado por `scripts/generar_mocks.py`. */
interface Ejemplo {
  pregunta: string
  herramienta: string
  respuesta: Respuesta
}

/** Pantalla estrecha: los diagramas pasan de fila a columna. */
function useEstrecho() {
  const consulta = '(max-width: 640px)'
  const [estrecho, setEstrecho] = useState(() => window.matchMedia(consulta).matches)
  useEffect(() => {
    const medios = window.matchMedia(consulta)
    const alCambiar = () => setEstrecho(medios.matches)
    medios.addEventListener('change', alCambiar)
    return () => medios.removeEventListener('change', alCambiar)
  }, [])
  return estrecho
}

function Enlaces({ numeros }: { numeros: NumeroAdr[] }) {
  return (
    <ul className={estilos.adr} aria-label="Decisiones de arquitectura">
      {numeros.map((numero) => (
        <li key={numero}>
          <a href={`${URL_ADR}${ADR[numero][1]}`} target="_blank" rel="noreferrer">
            ADR {numero} · {ADR[numero][0]}
          </a>
        </li>
      ))}
    </ul>
  )
}

function Bloque({
  id,
  titulo,
  texto,
  adr,
  children,
}: {
  id: string
  titulo: string
  texto: string
  adr: NumeroAdr[]
  children: ReactNode
}) {
  return (
    <section className={`panel ${estilos.bloque}`} aria-labelledby={id} data-bloque={id}>
      <h2 id={id}>{titulo}</h2>
      <p className="sub">{texto}</p>
      {children}
      <Enlaces numeros={adr} />
    </section>
  )
}

function Datos({ estrecho }: { estrecho: boolean }) {
  const [ref, visible] = useAlEntrar<HTMLDivElement>()
  const { datos: consulta } = useConsulta(() => api.partidos(), 'partidos')
  // El número de partidos sale de la API; Wyscout no cuenta partidos de la Euro.
  const partidos = consulta?.datos.length
  const nodos: Nodo[] = [
    {
      titulo: 'Fuentes',
      lineas: [partidos ? `StatsBomb: ${partidos} partidos` : 'StatsBomb: la Euro 2024', 'Wyscout: entrena el xT'],
    },
    { titulo: 'Bronze', lineas: ['JSON crudo,', 'tal como llega'] },
    { titulo: 'Silver', lineas: ['Aplanado y validado', 'con Pandera'] },
    { titulo: 'Gold', lineas: ['Tablas en PostgreSQL,', 'esquema gold'] },
  ]
  return (
    <div ref={ref} className={estilos.lienzo}>
      <Flujo
        nodos={nodos}
        hasta={visible ? nodos.length : 0}
        banda="Airflow orquesta todo el recorrido"
        escalonado
        vertical={estrecho}
        etiqueta="Los datos, de la fuente a Gold, con Airflow orquestando"
      />
    </div>
  )
}

const AGENTES: { agente: Agente; nombre: string; hace: string; noHace: string }[] = [
  {
    agente: 'observador',
    nombre: 'Observador',
    hace: 'Sigue el partido evento a evento y avisa de lo relevante con reglas fijas.',
    noHace: 'No usa LLM ni explica nada: solo avisa.',
  },
  {
    agente: 'analista',
    nombre: 'Analista',
    hace: 'Explica el porqué con herramientas que consultan las tablas de Gold.',
    noHace: 'Nunca calcula una cifra: solo interpreta las que devuelve el código.',
  },
  {
    agente: 'critico',
    nombre: 'Crítico',
    hace: 'Comprueba cada cifra contra Gold antes de dar por buena la respuesta.',
    noHace: 'No usa LLM: es código.',
  },
]

const RELEVO: Nodo[] = [
  { titulo: 'Observador', lineas: ['Mira el partido', 'y lanza la alerta'] },
  { titulo: 'Analista', lineas: ['Explica la alerta', 'con herramientas'] },
  { titulo: 'Crítico', lineas: ['Revisa cada cifra', 'y pone el sello'] },
]

function Agentes({ estrecho }: { estrecho: boolean }) {
  const [ref, visible] = useAlEntrar<HTMLDivElement>()
  return (
    <div ref={ref} className={estilos.lienzo}>
      <Flujo
        nodos={RELEVO}
        hasta={visible ? RELEVO.length : 0}
        escalonado
        vertical={estrecho}
        etiqueta="Los tres agentes, de la alerta al sello"
      />
      <ul className={`${estilos.agentes} ${visible ? estilos.dentro : ''}`}>
        {AGENTES.map(({ agente, nombre, hace, noHace }, i) => (
          <li key={agente} className={estilos.agente} style={{ transitionDelay: `${i * 0.25}s` }}>
            <Camiseta agente={agente} tamano={64} />
            <h3>{nombre}</h3>
            <p>
              <b>Hace</b> {hace}
            </p>
            <p className={estilos.noHace}>
              <b>No hace</b> {noHace}
            </p>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Un paso cada 1,5 s y una pausa larga con el sello puesto; luego vuelve a empezar. */
const TICS_POR_VUELTA = 9
const PASOS = 4

function Pregunta({ estrecho }: { estrecho: boolean }) {
  const [ref, visible] = useAlEntrar<HTMLDivElement>()
  const [ejemplo, setEjemplo] = useState<Ejemplo>()
  const reducido = sinMovimiento()
  // Con poco movimiento no hay bucle: se ve el estado final.
  const [tic, setTic] = useState(reducido ? PASOS : 0)

  useEffect(() => {
    let vigente = true
    import('../../mocks/datos/ejemplo-como-funciona.json').then(({ default: datos }) => {
      if (vigente) setEjemplo((datos as unknown as { ejemplo: Ejemplo }).ejemplo)
    })
    return () => {
      vigente = false
    }
  }, [])

  useEffect(() => {
    if (!visible || reducido) return
    const reloj = setInterval(() => setTic((t) => (t + 1) % TICS_POR_VUELTA), 1500)
    return () => clearInterval(reloj)
  }, [visible, reducido])

  if (!ejemplo)
    return (
      <div ref={ref} className={estilos.lienzo}>
        <Hueco texto="Cargando la pregunta de ejemplo…" />
      </div>
    )

  const { pregunta, herramienta, respuesta } = ejemplo
  const paso = visible ? Math.min(tic, PASOS) : 0
  const tabla = respuesta.fuentes[0]?.tabla ?? 'gold'
  const cifras = [...new Set(respuesta.veredicto.cifras_respaldadas.map((c) => c.cifra))]
  const nodos: Nodo[] = [
    { titulo: 'Analista', lineas: ['Llama a la herramienta', herramienta] },
    { titulo: 'Herramienta', lineas: ['Consulta la tabla', tabla] },
    { titulo: 'Crítico', lineas: ['Comprueba cada cifra:', cifras.join(' · ')] },
    {
      titulo: 'Sello',
      lineas: [`Revisado: ${respuesta.verificada ? 'verificado' : 'sin verificar'}`],
      sello: respuesta.verificada,
    },
  ]
  return (
    <div ref={ref} className={estilos.lienzo} data-paso={paso}>
      <p className={estilos.pregunta}>
        <span>Pregunta del chat</span>
        «{pregunta}»
      </p>
      <Flujo
        nodos={nodos}
        hasta={paso}
        activo={paso - 1}
        vertical={estrecho}
        etiqueta="Una pregunta de punta a punta"
      />
      <p className={`${estilos.respuesta} ${paso >= PASOS ? estilos.dentro : ''}`}>{respuesta.texto}</p>
    </div>
  )
}

function Rag({ estrecho }: { estrecho: boolean }) {
  const [ref, visible] = useAlEntrar<HTMLDivElement>()
  const nodos: Nodo[] = [
    { titulo: 'Fichas e informes', lineas: ['Una ficha por partido,', 'escrita desde Gold'] },
    { titulo: 'Embeddings', lineas: ['Cada fragmento pasa', 'a ser un vector'] },
    { titulo: 'pgvector', lineas: ['Índice en el mismo', 'PostgreSQL'] },
    { titulo: 'buscar_en_informes', lineas: ['Herramienta del Analista', 'para todo el torneo'] },
  ]
  return (
    <div ref={ref} className={estilos.lienzo}>
      <Flujo
        nodos={nodos}
        hasta={visible ? nodos.length : 0}
        escalonado
        vertical={estrecho}
        etiqueta="El RAG del torneo, de las fichas a la búsqueda"
      />
    </div>
  )
}

export default function ComoFunciona() {
  useTituloPagina('Cómo funciona')
  const estrecho = useEstrecho()
  return (
    <main className={estilos.pagina}>
      <h1>Cómo funciona</h1>
      <p className="sub">
        Las cifras se calculan en código, los agentes solo las interpretan y un Crítico rechaza todo lo que no
        tenga respaldo en los datos.
      </p>

      <Bloque
        id="datos"
        titulo="1 · Los datos"
        texto="Cada partido recorre tres capas. Airflow las orquesta y cada capa guarda un poco más limpio lo que recibe."
        adr={['0001', '0002', '0006']}
      >
        <Datos estrecho={estrecho} />
      </Bloque>

      <Bloque
        id="agentes"
        titulo="2 · Los tres agentes"
        texto="Cada uno hace una cosa y se le prohíbe lo que no le toca."
        adr={['0003', '0004']}
      >
        <Agentes estrecho={estrecho} />
      </Bloque>

      <Bloque
        id="pregunta"
        titulo="3 · Una pregunta, de punta a punta"
        texto="Una pregunta real del chat: ninguna cifra llega a la respuesta sin que el Crítico la haya comprobado."
        adr={['0004', '0005']}
      >
        <Pregunta estrecho={estrecho} />
      </Bloque>

      <Bloque
        id="rag"
        titulo="4 · El RAG del torneo"
        texto="Para lo que va más allá de un partido, el Analista busca en fichas e informes, y el Crítico verifica lo que saque de ahí."
        adr={['0007']}
      >
        <Rag estrecho={estrecho} />
      </Bloque>

      <section className={`panel ${estilos.bloque}`} aria-labelledby="ejemplo" data-bloque="ejemplo">
        <h2 id="ejemplo">5 · Un ejemplo de verdad</h2>
        <p className="sub">Un caso de la final, paso a paso, con los datos de ejemplo del propio proyecto.</p>
        <EjemploDeVerdad />
      </section>

      <Link to="/mi-partido" className={estilos.analiza}>
        Analiza tu partido
      </Link>
    </main>
  )
}
