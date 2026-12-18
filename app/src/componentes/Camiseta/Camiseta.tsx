// Los agentes son camisetas vistas de espaldas (skill pizarra-ui). La silueta y las
// medidas salen del prototipo aprobado.
import estilos from './Camiseta.module.css'

export type Agente = 'observador' | 'analista' | 'critico'
export type Estado = 'reposo' | 'trabajando' | 'contento' | 'duda'

const SILUETA = 'M15 5l5-2c1.5 3 6.5 3 8 0l5 2 11 9-5 7-4-3v26H13V18l-4 3-5-7z'

const AGENTES: Record<Agente, { nombre: string; dorsal?: number; clase: string }> = {
  observador: { nombre: 'Observador', dorsal: 7, clase: estilos.observador! },
  analista: { nombre: 'Analista', dorsal: 10, clase: estilos.analista! },
  critico: { nombre: 'Crítico', clase: estilos.critico! },
}

const ESTADOS: Record<Estado, string> = {
  reposo: 'en reposo',
  trabajando: 'trabajando',
  contento: 'contento',
  duda: 'con dudas',
}

interface Props {
  agente: Agente
  estado?: Estado
  /** Lado en píxeles. */
  tamano?: 20 | 28 | 64
}

export default function Camiseta({ agente, estado = 'reposo', tamano = 28 }: Props) {
  const { nombre, dorsal, clase } = AGENTES[agente]
  return (
    <svg
      className={`${estilos.camiseta} ${clase}`}
      width={tamano}
      height={tamano}
      viewBox="0 0 48 48"
      role="img"
      aria-label={`${nombre}, ${ESTADOS[estado]}`}
    >
      <g className={estado === 'trabajando' ? estilos.balanceo : undefined}>
        <path className={estilos.tela} d={SILUETA} />
        {/* El nombre solo se lee en la camiseta grande. */}
        {tamano === 64 && (
          <text className={estilos.nombre} x="24" y="19" textLength="19" lengthAdjust="spacingAndGlyphs">
            {nombre.toUpperCase()}
          </text>
        )}
        {dorsal ? (
          <text className={estilos.dorsal} x="24" y="35">
            {dorsal}
          </text>
        ) : (
          <>
            <rect className={estilos.insignia} x="16" y="23" width="16" height="12" rx="1.5" />
            <text className={estilos.var} x="24" y="32">
              VAR
            </text>
          </>
        )}
        {estado === 'trabajando' && (
          <g className={estilos.puntos}>
            <circle cx="19" cy="40" r="1.7" />
            <circle cx="24" cy="40" r="1.7" />
            <circle cx="29" cy="40" r="1.7" />
          </g>
        )}
      </g>
      {estado === 'contento' && (
        <g className={`${estilos.distintivo} ${estilos.contento}`}>
          <circle cx="40" cy="40" r="8" />
          <path d="M36 40.3l2.8 2.8 5.2-6" />
        </g>
      )}
      {estado === 'duda' && (
        <g className={`${estilos.distintivo} ${estilos.duda}`}>
          <circle cx="40" cy="40" r="8" />
          <path d="M37.2 38c0-4 6-4 6-.4 0 2.4-3.2 2.4-3.2 4.6M40 45v.1" />
        </g>
      )}
    </svg>
  )
}
