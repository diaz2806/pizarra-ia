---
name: pizarra-ui
description: Lenguaje visual y reglas de frontend de Pizarra IA. Úsala siempre que crees o cambies algo en app/ (componentes, estilos, animaciones, pantallas) o revises un cambio visual.
---

# Pizarra IA · lenguaje visual

La app es **una pizarra táctica de vestuario**: fondo de pizarra verde oscuro, trazos de tiza, y tres
agentes con personaje propio que comentan el partido. Tiene que llamar la atención en un vídeo de
3 minutos y, a la vez, dejar leer cada cifra con su fuente. Si una pantalla parece un panel de
administración genérico, está mal.

## Idea central

- **El campo es la pizarra.** Ocupa el centro y es lo más grande de la pantalla. Todo lo demás gira
  alrededor de lo que pasa en él.
- **Los agentes son personajes**, no logs. Cada alerta la firma un personaje con su globo de texto.
- **La verdad se ve.** Toda cifra lleva cerca su fuente (chip pequeño con la tabla de Gold) y las
  respuestas verificadas llevan el sello del Crítico. Lo no verificado se ve distinto (trazo
  discontinuo y etiqueta «sin verificar»).

## Paleta (variables CSS en `app/src/estilos/tokens.css`)

| Token | Valor | Uso |
| --- | --- | --- |
| `--pizarra` | `#1b2a23` | Fondo general |
| `--pizarra-clara` | `#24382e` | Paneles y tarjetas |
| `--tiza` | `#efeadf` | Texto principal, líneas del campo |
| `--tiza-tenue` | `#efeadf99` | Texto secundario |
| `--tiza-amarilla` | `#f2cf5b` | **El único color de énfasis**: alerta activa, momento clave, foco |
| `--tiza-roja` | `#ee8b7f` | Errores y «sin verificar» |
| `--verificado` | `#8fd3a5` | Sello del Crítico |

Los colores de cada selección salen de los datos (local y visitante) y solo se usan en sus
jugadores, tiros y líneas de pase, nunca en la interfaz. Contraste mínimo AA en todo el texto.

## Tipografía (con `@fontsource`, nada desde CDN)

- **Títulos y rótulos a mano:** `Caveat Brush` (aspecto de tiza). Solo títulos, nombres de
  personaje y rótulos del campo; nunca en párrafos ni en cifras.
- **Texto:** `IBM Plex Sans`.
- **Cifras:** `IBM Plex Mono` con números tabulares, para que las estadísticas no bailen.

## Textura y trazo

- Fondo con una textura sutil de pizarra (ruido SVG en `feTurbulence`, opacidad ≤ 6 %), sin imágenes.
- Líneas del campo y trazos con un filtro SVG de «tiza» (bordes ligeramente irregulares). Un solo
  filtro reutilizado, definido una vez.
- Esquinas suaves (8 px), sin sombras duras: profundidad con tonos de `--pizarra-clara`.

## El campo (componente `Campo`)

- SVG con el sistema de coordenadas de StatsBomb (120 × 80), escalado al contenedor.
- Pases: línea de tiza que se dibuja (`stroke-dashoffset`) y se desvanece en 2 s.
- Tiros: estrella cuyo tamaño es el xG. Gol: destello amarillo y el marcador cambia.
- Presión y recuperaciones: puntos pequeños que se apagan solos.
- Rótulos de jugador a mano, solo cuando aportan (quién tira, quién recibe un pase clave).

## Los personajes (componente `Personaje`, SVG propio, nada de imágenes externas)

| Personaje | Animal | Papel | Detalle |
| --- | --- | --- | --- |
| **Observador** | Búho | Avisa de lo que pasa (reglas, sin LLM) | Prismáticos; ojos que se abren cuando salta una alerta |
| **Analista** | Zorro | Explica el porqué con el LLM | Libreta y lápiz; escribe mientras el LLM responde |
| **Crítico** | Castor | Comprueba cada cifra | Lupa; pone el sello «VERIFICADO» o tacha en rojo |

Estados de cada personaje: `reposo`, `trabajando`, `contento`, `duda`. Animaciones cortas (≤ 600 ms)
y en bucle solo mientras trabajan. Todos con el mismo trazo de tiza que el campo.

## Disposición de la pantalla principal (`/partido/:id`)

1. Arriba, el marcador a mano y los controles del replay (play, pausa, ×1 · ×10 · ×30, minuto).
2. Centro, el campo, lo más grande posible.
3. A la derecha, el **vestuario**: las alertas, cada una firmada por su personaje con su globo,
   el sello del Crítico y los chips de fuente.
4. Abajo, la **línea del partido**: barras de dominio por tramos (field tilt) con marcas en los
   minutos de cada alerta. Al pulsar una marca, el replay salta a ese minuto.
5. Pestañas secundarias: **Informe** (Markdown del informe verificado) y **Pregunta** (chat con el
   Analista, con fuentes en cada respuesta).

En móvil (≤ 768 px) el vestuario pasa debajo del campo. La app se presenta en escritorio, pero en
móvil tiene que verse bien.

## Movimiento

- Animaciones con CSS y SVG; nada de librerías de animación salvo que un encargo lo pida.
- Respeta `prefers-reduced-motion`: sin animaciones de trazo, cambios instantáneos.
- Nada parpadea más de 3 veces por segundo.

## Reglas técnicas

- React + Vite + TypeScript estricto. Estado local y un cliente de API tipado en `app/src/api/`.
- Las cifras nunca se calculan en el frontend: vienen de la API con su fuente.
- Textos de la interfaz en español; nombres del dominio de `AGENTS.md`.
- Accesible: roles ARIA en los controles del replay, foco visible en amarillo, `alt` o `aria-label`
  en cada SVG con significado.

## Cómo se revisa un cambio visual

Los tests no ven la pantalla. Todo cambio visual se revisa con capturas:

1. `npm run captura` (Playwright) genera PNG de cada pantalla a 1440 × 900 y a 390 × 844 en
   `app/capturas/`, con datos de ejemplo de `app/src/mocks/`.
2. El Revisor **abre las capturas** y comprueba esta lista: el campo es lo más grande; solo hay un
   color de énfasis; cada cifra tiene fuente; los personajes se distinguen; nada se corta en móvil;
   el texto se lee sobre la pizarra.
3. Las capturas no se suben al repo (están en `.gitignore`); en el PR se describe qué se vio.
