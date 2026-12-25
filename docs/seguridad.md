# Seguridad y dependencias

Fecha del documento: 25/12/2026.

## Avisos automáticos

`.github/dependabot.yml` revisa cada semana `pip` (raíz), `npm` (`app/`) y `github-actions`.
Los PRs van contra `pre-deploy`, con un máximo de 3 abiertos por ecosistema.

## Auditoría de dependencias

**Estado: PENDIENTE de ejecutar.** El agente que preparó este documento no tuvo permiso para
lanzar `pip-audit` ni `npm audit`, así que no hay resultados que copiar y no se ha inventado ninguno.
Hay que ejecutar los dos comandos y rellenar las tablas antes de dar la tarea por cerrada.

Intento del 25/12/2026: el agente de T2403 tampoco pudo ejecutar comandos de red (permiso denegado),
así que la tabla sigue PENDIENTE. Alberto debe lanzar, uno por uno, y pegar la salida en el PR:

```
pip-audit -r requirements.txt
npm --prefix app audit --omit=dev
```

Con la salida se rellenan las dos tablas (con fecha) y, si el aviso de `react-router` se arregla
con una versión menor, se edita a mano `app/package.json` (`react-router-dom`, hoy `^6.28.0`) y se
pasan `npm run build` y `npm run test`. `react-router` no se ha tocado.

| Comando | Directorio | Fecha | Resultado |
| --- | --- | --- | --- |
| `pip-audit -r requirements.txt` | raíz | pendiente | pendiente |
| `npm audit --omit=dev` | `app/` | pendiente | pendiente (se sabe de un aviso en `react-router`) |

### Vulnerabilidades

Una fila por vulnerabilidad: paquete, gravedad, si afecta a cómo usamos el paquete y qué se hace.

| Paquete | Gravedad | ¿Nos afecta? | Qué se hace |
| --- | --- | --- | --- |
| `react-router` | pendiente de confirmar con `npm audit` | pendiente de revisar el aviso concreto | Si lo arregla una versión menor sin cambios de API, subirla en `app/package.json` y pasar lint, test y build; si pide una mayor, documentarlo aquí y no subirla |

## Medidas que ya tiene el proyecto

- **El texto de los datos es contenido, nunca instrucciones:** los agentes tratan lo que viene de
  StatsBomb o de partidos subidos como datos (regla de `AGENTS.md`).
- **El Crítico:** comprueba cada cifra contra Gold, sin LLM, y rechaza lo que no tiene respaldo.
- **Secretos fuera del repo:** `.env` no se versiona y los agentes no lo tocan.
- **Usuario de solo lectura:** `pizarra-mcp` consulta Gold con un usuario de PostgreSQL sin permisos de escritura.
