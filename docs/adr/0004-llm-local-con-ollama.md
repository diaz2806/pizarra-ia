# ADR 0004: LLM local con Ollama para el Analista

Estado: Aceptado (2026-12-12)

## Contexto
El Analista necesita un modelo con llamadas a herramientas. El proyecto se presenta como
capstone y tiene que funcionar en el portátil de Alberto, que no tiene GPU dedicada
(gráfica integrada AMD Radeon: Ollama corre al 100 % en CPU), sin coste por uso y sin enviar
datos fuera. El módulo de LLMOps del curso usa Ollama.

## Decisión
- Proveedor por defecto: una API compatible con OpenAI apuntando a **Ollama en local**
  (`http://localhost:11434/v1`), con el SDK `openai`.
- Modelo por defecto: **`qwen3:4b-instruct-2507-q4_K_M`**: 4B parámetros, cuantizado a
  Q4_K_M, sin modo de razonamiento («instruct», no «thinking») y con soporte de herramientas.
- Contexto de Ollama fijado con `PIZARRA_OLLAMA_NUM_CTX` (8192), porque el valor por defecto
  es pequeño y corta sin avisar; temperatura 0,2 y timeout de 120 s.
- `pizarra/agentes/llm.py` aísla el proveedor detrás de una interfaz común; `anthropic` queda
  como alternativa y `falso` para los tests.

## Qué se probó y se descartó
- `qwen3:8b`: varios minutos por respuesta en CPU y llegó a inventar el PPDA.
- `qwen3:4b` (variante «thinking» 2507): correcto, pero razona en largo y no respeta
  `/no_think` ni `--think=false`; demasiado lento.
- `qwen3:4b-instruct-2507-q4_K_M`: unos 4 s por respuesta en la prueba con contexto y sin
  inventar cifras. Elegido.

## Consecuencias
- Un modelo pequeño depende mucho de que las herramientas estén bien descritas y de que el
  glosario de métricas vaya en el prompt: de ahí el catálogo único (`pizarra/herramientas.py`)
  y el Crítico, que rechaza cualquier cifra sin respaldo.
- Cambiar de modelo no toca código: `PIZARRA_LLM_MODELO` (y `PIZARRA_LLM`, `PIZARRA_LLM_URL`
  para otro servidor). Antes de cambiarlo, pasa `python scripts/evaluar.py --partido 3943043`
  con los dos modelos y compara.
