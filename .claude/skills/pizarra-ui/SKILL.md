---
name: pizarra-ui
description: Lenguaje visual y de UX de la app de Pizarra IA (carpeta app/). Úsala siempre que crees o cambies pantallas, componentes, estilos, gráficos o textos de la interfaz, y al revisar un PR que toque app/.
---

# Pizarra IA · interfaz

La app es un **centro del partido** para analizar la Euro 2024 con agentes: se elige un partido, se
reproduce, los agentes avisan y explican, y se pueden hacer preguntas. Debe sentirse como una
**noche de final bajo los focos**: retransmisión de televisión y app de estadísticas buena (FotMob,
The Athletic, Opta Analyst), no un panel de administración ni una pizarra que lo ocupe todo.

La referencia visual aprobada es `docs/diseno/prototipo-partido.html`. Ábrela antes de empezar y,
si algo de esta skill y el prototipo no coinciden, manda el prototipo y avisa en el PR.

## Marca: TacticFox

La app se llama **TacticFox** (el repo y el paquete siguen siendo `pizarra-ia` y `pizarra`).

- **Logo:** la ilustración del zorro con prismáticos que eligió Alberto
  (`docs/diseno/marca/tacticfox-original.jpg`; recortada con las esquinas transparentes en `tacticfox-logo.png`). No se redibuja, no se simplifica y no se le
  añade texto: es la imagen tal cual en todos los tamaños.
  - `app/public/tacticfox-logo.png` (768 px, esquinas transparentes): splash.
  - `app/public/tacticfox-logo-128.png`: cabecera, a 32 px.
  - `app/public/favicon-32.png` y `apple-touch-icon.png`: favicon e icono de móvil.
- **Nombre:** «Tactic» en `--cal` y «Fox» en `--zorro`, en Barlow Condensed 700. La imagen no
  lleva el nombre; el nombre siempre lo escribe la app al lado o debajo.
- **Splash** (`app/src/componentes/Splash/`): al entrar, el logo en grande con el nombre y el
  lema «El partido, explicado con datos»; se desvanece solo a los ~2 s, o antes al pulsar.
  Una vez por sesión, y nunca en las capturas automáticas (`navigator.webdriver`).
- **`--zorro: #F07A2B`** es el color de la marca y se usa solo en el nombre. En la interfaz el
  énfasis sigue siendo `--amarilla` (aviso del Observador).
- El zorro es la marca de la app, no un personaje: los agentes siguen siendo las camisetas.

## Para quién y para qué

- Público: aficionado que entiende de fútbol y quiere saber **por qué** pasó algo, no solo qué pasó.
- Tarea principal de cada pantalla, en una frase:
  - Inicio: elegir un partido.
  - Partido: ver cómo cambió el partido y entender cada momento clave.
- Cada cifra que se ve lleva su fuente a un clic: un icono ⓘ (`ChipFuente`) en la esquina de su
  tarjeta (`.con-fuente` junto al título) que despliega la tabla de Gold y los filtros. Además,
  al pie de cada vista, «Fuentes de esta vista» (`FuentesVista`) las junta todas. Es una regla
  del proyecto (AGENTS.md), no un adorno.

## Tokens

Defínelos una vez en `app/src/estilos/tokens.css` y no escribas colores sueltos en componentes.

| Token | Valor | Uso |
| --- | --- | --- |
| `--estadio` | `#0F1E2E` | fondo de la app (cielo nocturno) |
| `--grada` | `#16293D` | superficies: paneles, tarjetas |
| `--grada-alta` | `#1E3550` | superficie elevada, hover, campo activo |
| `--linea` | `#2A4057` | bordes y separadores |
| `--cal` | `#F3F5F2` | texto principal y líneas del campo (la cal) |
| `--cal-tenue` | `#9FB0BF` | texto secundario |
| `--cesped` | `#2E7D4F` / `--cesped-claro` `#358C59` | campo (franjas de corte) y estado «verificado» |
| `--amarilla` | `#F5C518` | **único color de énfasis**: alertas, gol, elemento activo |
| `--roja` | `#E5484D` | «sin verificar», errores |
| `--zorro` | `#F07A2B` | solo la marca (logotipo y mascota) |

- Los colores de tarjeta tienen significado futbolero: **amarilla = aviso del Observador**,
  **roja = el Crítico no lo valida**, **césped = verificado**. No los uses para decorar.
- Cada selección se pinta con su color principal (`app/src/estilos/selecciones.ts`), siempre en
  puntos, bordes o franjas finas, nunca de fondo de grandes áreas. Si dos colores chocan, la
  visitante usa el secundario.
- Contraste mínimo AA (4,5:1 en texto normal). Nunca transmitas algo solo con color: añade forma o texto.

## Tipografía

- Una sola familia en dos anchos, con `@fontsource` (nada desde CDN):
  - **Barlow Condensed** 600/700: marcador, dorsales, títulos y cifras grandes (aire de rotulación de estadio).
  - **Barlow** 400/500/600: todo lo demás.
- Cifras siempre con `font-variant-numeric: tabular-nums` para que no bailen en el replay.
- Escala: 12 · 14 · 16 · 20 · 28 · 40 · 64 px. Texto de lectura a 16 px, líneas de ≤ 70 caracteres.
- Mayúsculas solo donde el fútbol las usa: siglas de selección (ESP, ENG) y nombres en el dorsal.
  Nada de etiquetas en mayúsculas espaciadas encima de cada bloque.

## Composición de la pantalla de partido

Escritorio (≥ 1200 px), rejilla de 12 columnas, 24 px de separación:

```
┌──────────────────────────── cabecera fina: Pizarra IA · selector de partido ───────────────┐
│  MARCADOR tipo televisión: bandera ESP 2 – 1 ENG bandera  ·  minuto  ·  controles replay   │
├──────────────────────────────────────────────┬─────────────────────────────────────────────┤
│ CAMPO (7 col) con capas: Jugadas·Tiros·Red   │ VESTUARIO (5 col): feed de alertas          │
│ proporción 3:2, nunca más alto que 60 vh     │ tarjeta amarilla + explicación + sello VAR  │
├──────────────────────────────────────────────┤ (scroll propio)                             │
│ MOMENTUM: dominio por tramo, marcas de alerta│                                             │
├──────────────────────────────────────────────┴─────────────────────────────────────────────┤
│ CARA A CARA: barras enfrentadas (xG, tiros, pases, acierto, dominio) │ PREGUNTA al Analista │
└────────────────────────────────────────────────────────────────────────────────────────────┘
```

- **El campo es una pieza, no el fondo.** Ocupa como mucho 7 de 12 columnas y el 60 % del alto.
  Lo memorable de la app es el campo vivo; todo lo demás es sobrio y ordenado.
- Inicio: el **cuadro de eliminatorias** de la Euro (octavos → final) como pieza principal, y
  debajo los grupos A–F en lista compacta. Cada partido es una fila clicable con siglas, resultado
  y fecha.
- Móvil (≤ 768 px): marcador fijo arriba, el campo a todo el ancho y debajo pestañas
  **Directo · Vestuario · Datos · Pregunta** (barra inferior, botones de ≥ 44 px).
- Tableta (769–1199 px): campo y momentum arriba a todo el ancho, vestuario y cara a cara en dos columnas.

## Componentes clave

**Marcador** (`Marcador/`): como el rótulo de televisión. Siglas y bandera de cada selección, goles
en Barlow Condensed 64 px, minuto del replay con un punto que late en amarillo mientras reproduce.
Debajo, goleadores con su minuto en texto pequeño.

**Campo** (`Campo/`): SVG en el sistema de StatsBomb (120 × 80). Césped con franjas de corte
alternas (`--cesped` / `--cesped-claro`), líneas en `--cal` al 70 %. Cada selección ataca hacia
x = 120 en sus datos: la visitante se dibuja invertida. Capas:
- *Jugadas*: los pases de los últimos ~8 s como flechas finas que se desvanecen; el que lleva a un
  tiro se resalta en amarillo.
- *Tiros*: círculos con área proporcional al xG; gol relleno en amarillo con anillo; fallado solo contorno.
- *Red de pases*: nodos con el dorsal en la posición media, grosor de enlace por número de pases.
Siempre con leyenda corta debajo («Tamaño = xG»).

**Momentum** (`Momentum/`): barras divergentes por tramo de 15': hacia arriba la local, hacia abajo
la visitante, con el color de cada una. Marcas verticales en los minutos de gol y de alerta; al
pulsar una, el replay salta allí. Es nuestra versión del gráfico de momentum de FotMob.

**Vestuario** (`Vestuario/`): lista de alertas de más nueva a más vieja. Cada alerta es una
**tarjeta amarilla** (rectángulo vertical pequeño en `--amarilla` junto al minuto), título corto,
quién la firma (la camiseta del Observador) y, si aún no está explicada, botón «¿Por qué?». El
Analista explica solo las alertas que el Crítico verifica (llegan por el replay y se marcan «lo ha
explicado sin que se lo pidas»). La explicación del Analista se despliega debajo y termina con el **sello VAR** del Crítico: «Revisado: verificado» en `--cesped`
con el ⓘ de cada fuente, o «Revisado: sin verificar» en `--roja` con el motivo.

**Cara a cara** (`CaraACara/`): filas con la cifra de cada selección a los lados y una barra
partida en el centro (como las estadísticas de FotMob). La cifra mayor en `--cal`, la menor en `--cal-tenue`.

**Pregunta** (`Pregunta/`): chat compacto. Propuestas de pregunta en chips («¿Por qué España
dominó el último tramo?»). Mientras el Analista trabaja, su camiseta en estado `trabajando`.
Cada respuesta con sus fuentes y el sello VAR.

## Los agentes: camisetas con dorsal

Nada de animales, mascotas ni emojis. Cada agente es **una camiseta vista de espaldas**, en SVG
propio, con su nombre y dorsal, como las que se cuelgan en el vestuario:

| Agente | Camiseta | Dorsal | Papel futbolero |
| --- | --- | --- | --- |
| Observador | blanca (`--cal`) con número en `--estadio` | 7 | el que ve el espacio y avisa |
| Analista | verde (`--cesped`) con número en `--cal` | 10 | el que piensa el partido y lo explica |
| Crítico | negra de árbitro con ribete `--amarilla` | sin número, insignia VAR | revisa cada cifra antes de darla por buena |

Estados (`<Camiseta agente="analista" estado="trabajando" />`):
- `reposo`: quieta.
- `trabajando`: leve balanceo, como colgada en la percha, y tres puntos bajo el dorsal.
- `contento`: pequeño distintivo con ✓ en `--cesped`.
- `duda`: distintivo con «?» en `--amarilla`.

Animaciones cortas (≤ 600 ms o en bucle suave), y con `prefers-reduced-motion` todo queda quieto.

## Movimiento

- Un único momento orquestado: **el gol** (destello amarillo en el campo, el marcador cambia con
  un giro de cifra, aparece la tarjeta en el vestuario). Todo lo demás, transiciones de 150–200 ms
  que responden a lo que hace el usuario.
- Nada de entradas con fundido y deslizamiento en cada bloque ni hovers en todas las tarjetas.

## Textos

- Español claro, frases cortas y en voz activa. Los términos del dominio (partido, selección,
  jugador, evento, tramo, alerta, informe) siempre iguales; métricas con su nombre del glosario
  (xG, PPDA, dominio territorial).
- Botones que dicen lo que hacen: «Reproducir», «Explicar alerta», «Preguntar». Sin «→» al final.
- Vacíos y errores dicen qué hacer: «Aún no hay alertas. Pulsa Reproducir para empezar el partido».

## Lo que delata una interfaz genérica (evítalo)

- Tarjetas idénticas con el mismo radio y la misma sombra gris en todo. Aquí: radios de 4 px en
  datos, 12 px en paneles; sin sombras, la profundidad viene de `--grada` / `--grada-alta`.
- Degradados de adorno, morados, glassmorphism, iconos 3D.
- Inter, Roboto, Arial o la fuente del sistema.
- Etiquetas en mayúsculas encima de cada sección, numeración 01/02/03 sin secuencia real,
  cadenas «A · B · C» como metadatos.
- Un número enorme con una etiqueta pequeña y un degradado como «héroe».

## Calidad mínima (sin anunciarla)

- Teclado: todo se maneja con Tab/Enter/Espacio, foco visible en `--amarilla`; el replay con Espacio (play/pausa) y ←/→ (±1 min).
- `aria-live="polite"` en el vestuario para que un lector de pantalla anuncie alertas nuevas.
- Rendimiento: el campo pinta solo los eventos visibles; nada de re-renderizar 3.300 eventos por fotograma.
- Sin dependencias pesadas de gráficos: SVG propio. Iconos de `lucide-react` si hacen falta.

## Revisión visual (obligatoria en todo PR que toque app/)

1. `npm run captura` genera PNG de cada ruta a 1440 × 900 y 390 × 844 en `app/capturas/`
   usando los mocks de `app/src/mocks/`.
2. **Abre las capturas** (con la herramienta de lectura de imágenes) y comprueba esta lista. En el
   PR, una línea por punto con lo que ves:
   - ¿Se entiende en 3 segundos qué partido es, cómo va y qué es lo más importante?
   - ¿El campo cabe sin dominar la pantalla y se lee la leyenda?
   - ¿Solo hay un color de énfasis (amarilla) y se usa para lo que importa?
   - ¿Las cifras están alineadas y con su fuente a mano?
   - ¿Algo de la lista «Lo que delata una interfaz genérica»?
   - ¿Móvil sin scroll horizontal y con botones de ≥ 44 px?
3. Antes de dar el PR por bueno: quita un adorno («mírate al espejo y quita un accesorio»).

## Stack

React 18 + Vite + TypeScript estricto en `app/`. CSS Modules + `tokens.css` (sin Tailwind ni
librerías de componentes). Cliente de API tipado en `app/src/api/`; mientras la API no responda,
mocks en `app/src/mocks/` generados de `tests/fixtures/` de la final.

## De dónde sale esta skill

Adapta al proyecto las ideas de dos skills de diseño muy usadas con Claude Code:
`frontend-design` de Anthropic (anclar el diseño en el mundo del producto, un solo elemento
memorable, lista de rasgos genéricos que evitar, revisar con capturas) e Impeccable de Paul Bakaus
(contexto de diseño fijo en el repo y revisión con lista de anti‑patrones). Si están instaladas,
úsalas como apoyo, pero manda esta skill.
