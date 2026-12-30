import { api, type Partido } from "../../api";
import Cesped from "../../componentes/Campo/Cesped";
import ChipFuente from "../../componentes/ChipFuente/ChipFuente";
import TarjetaCifra from "../../componentes/TarjetaCifra/TarjetaCifra";
import { useConsulta } from "../../useConsulta";
import estilos from "./Jugador.module.css";

const COLUMNAS = 24;
const FILAS = 16;
const cifra = (n: number, d: number) =>
  n.toLocaleString("es-ES", {
    minimumFractionDigits: d,
    maximumFractionDigits: d,
  });

/**
 * Con seguimiento (ADR 0020): por dónde anduvo el jugador todo el partido, como mapa de
 * calor, y lo que corrió. Atacando hacia la derecha, sea local o visitante. Sin seguimiento
 * (o si el jugador no se pudo cruzar con PFF), no sale.
 */
export default function PorDondeAnduvo({
  partido,
  jugadorId,
  color,
}: {
  partido: Partido;
  jugadorId: number;
  color: string;
}) {
  const { datos } = useConsulta(
    () => api.seguimientoDeJugador(partido.id, jugadorId),
    `${partido.id}/${jugadorId}/seguimiento`,
  );
  const suyo = datos?.datos;
  if (!datos || !suyo || suyo.calor.fotogramas === 0) return null;
  const maximo = Math.max(...suyo.calor.celdas.map((c) => c[2]), 0.0001);
  const ancho = 120 / COLUMNAS;
  const alto = 80 / FILAS;
  const zona = suyo.calor.celdas[0];
  return (
    <section aria-labelledby="por-donde" className={estilos.porDonde}>
      <div className="con-fuente">
        <h2 id="por-donde">Por dónde anduvo</h2>
        <ChipFuente fuente={datos.fuente} />
      </div>
      <svg
        viewBox="0 0 120 80"
        className={estilos.calor}
        role="img"
        aria-label={`Mapa de calor de ${suyo.nombre}, atacando hacia la derecha`}
      >
        <defs>
          <filter
            id="difuminar-calor"
            x="-10%"
            y="-10%"
            width="120%"
            height="120%"
          >
            <feGaussianBlur stdDeviation="2.6" />
          </filter>
        </defs>
        <Cesped apagado />
        <g filter="url(#difuminar-calor)">
          {suyo.calor.celdas.map(([c, f, valor]) => (
            <rect
              key={`${c}-${f}`}
              x={c * ancho}
              y={f * alto}
              width={ancho}
              height={alto}
              fill={color}
              fillOpacity={Math.min(0.12 + (valor / maximo) * 0.85, 0.95)}
            />
          ))}
        </g>
        {zona && (
          <circle
            cx={(zona[0] + 0.5) * ancho}
            cy={(zona[1] + 0.5) * alto}
            r={1.6}
            className={estilos.zonaCalor}
          />
        )}
      </svg>
      {suyo.fisico && (
        <ul className={estilos.tarjetas} data-tarjetas>
          <TarjetaCifra
            nombre="Kilómetros"
            valor={`${cifra(suyo.fisico.distancia, 1)} km`}
            fuente={datos.fuente}
          />
          <TarjetaCifra
            nombre="Velocidad punta"
            valor={`${cifra(suyo.fisico.punta, 1)} km/h`}
            fuente={datos.fuente}
          />
          <TarjetaCifra
            nombre="Sprints"
            valor={cifra(suyo.fisico.sprints, 0)}
            nota="A 25 km/h o más"
            fuente={datos.fuente}
          />
        </ul>
      )}
    </section>
  );
}
