# ADR 0009: Demo estática en GitHub Pages

Estado: Aceptado (2026-12-21, decisión de Alberto). Complementa el [ADR 0005](0005-api-y-frontend.md) y el [ADR 0004](0004-llm-local-con-ollama.md) sin modificarlos: la API y el modo con servidor siguen igual.

## Contexto
El Analista usa un modelo local (Ollama, ADR 0004) y la API necesita PostgreSQL con Gold. Ninguna de las dos cosas se puede alojar gratis, y el proyecto necesita una demo que cualquiera pueda abrir con un enlace para la entrega.

## Decisión
**Opción A: web estática.** La app se publica en GitHub Pages con los datos, las alertas y las respuestas precalculados desde Gold.

- `pizarra/estatico.py` y `scripts/exportar_estatico.py` guardan en JSON lo que responde la API (sin una segunda implementación) y las cachés verificadas de `informes/`.
- La app, con `VITE_MODO=estatico`, usa `clienteEstatico` y `HashRouter`, y avisa de que son datos precalculados.
- `scripts/publicar_demo.ps1` encadena precalentar, exportar, compilar y publicar `app/dist` en la rama `gh-pages`. Pages se activa a mano en los ajustes del repo.

### Por qué no las otras
- **B, API de Claude en vivo:** permitiría preguntas libres, pero cuesta dinero por uso, exige guardar una clave en un servidor y abre la demo a abusos. No cabe en una demo gratuita y sin secretos.
- **C, sin despliegue:** el vídeo y el README bastan para explicarlo, pero nadie podría probar la app sin montar Docker, Ollama y Gold.

## Consecuencias
+ Gratis, sin servidor, sin secretos y sin modelo en marcha.
+ Cada cifra de la demo sigue saliendo de Gold: es lo que respondió la API al exportar.
- **La demo no responde preguntas nuevas:** solo las propuestas con respuesta guardada. Con el proyecto en local se puede preguntar lo que se quiera.
- **Hay que regenerarla cuando cambien los datos, las métricas o el modelo** (`scripts/publicar_demo.ps1`, ver la sección [Demo del README](../../README.md#demo)). Si no, muestra datos viejos.
- **B queda abierta:** el cliente de la app es una interfaz (`ClienteApi`), así que una API alojada se puede añadir más adelante sin rehacer la app.
