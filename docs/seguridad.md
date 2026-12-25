# Seguridad y dependencias

Fecha del documento: 25/12/2026.

## Avisos automáticos

`.github/dependabot.yml` revisa cada semana `pip` (raíz), `npm` (`app/`) y `github-actions`.
Los PRs van contra `pre-deploy`, con un máximo de 3 abiertos por ecosistema.

## Auditoría de dependencias

Ejecutada el 25/12/2026 sobre `pre-deploy`.

| Comando | Directorio | Resultado |
| --- | --- | --- |
| `pip-audit -r requirements.txt` | raíz | 1 vulnerabilidad conocida en 1 paquete (`pillow`), sin versión que la arregle |
| `npm audit --omit=dev` | `app/` | 2 avisos: `react-router` (alto) y `react-router-dom` (moderado), en la 6.30.6 instalada |

### Vulnerabilidades

| Paquete | Aviso | Gravedad | ¿Nos afecta? | Qué se hace |
| --- | --- | --- | --- | --- |
| `pillow` 13.0.0 (dependencia indirecta, vía `matplotlib` y `mplsoccer`) | CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9: `ImageMath` se cae al dividir `INT32_MIN` entre −1 en una imagen de modo `I` (por ejemplo, de un TIFF manipulado) | sin calificar | **No.** El proyecto no abre imágenes de terceros ni usa `ImageMath`: Pillow solo lo usa matplotlib para guardar los gráficos que genera el propio código. | Nada por ahora: no hay versión arreglada. Dependabot avisará cuando salga. |
| `react-router` / `react-router-dom` 6.30.6 | GHSA-wrjc-x8rr-h8h6 (redirección abierta con `\` en `<Link>` y `useNavigate`) | alto | **Poco.** Todos los `<Link>` y `navigate()` de la app usan rutas internas escritas en el código, con ids numéricos; ninguno arma la ruta con texto de quien visita. | Documentado. El arreglo es la 7.x, que es una versión mayor: según el criterio de la T2403, no se sube en este PR. |
| ídem | GHSA-337j-9hxr-rhxg (inyección en `deserializeErrors()` al hidratar con SSR) | alto | **No.** La app no usa SSR: es una SPA de Vite y la demo es estática. | Ídem. |
| ídem | GHSA-7m2v-44vx-v55w (redirección abierta con tabulador en `redirect()`) | alto | **No.** La app no usa `redirect()` de los loaders. | Ídem. |
| ídem | GHSA-x8j4-g9rr-8j87 (ReDoS en `matchPath`/`matchRoutes` con barras finales) | moderado | **Muy poco.** Una URL manipulada solo puede ralentizar el navegador de quien la abre; no hay servidor que tumbar. | Ídem. |

**Pendiente (decisión de Alberto):** pasar a React Router 7. Con las rutas que tiene la app, el cambio es sobre todo de imports (`react-router-dom` → `react-router`) y probarlo con lint, test, build y capturas. Es una tarea pequeña para un lote, pero cambia una dependencia mayor justo antes de la entrega.

## Medidas que ya tiene el proyecto

- **El texto de los datos es contenido, nunca instrucciones:** los agentes tratan lo que viene de
  StatsBomb o de partidos subidos como datos (regla de `AGENTS.md`).
- **El Crítico:** comprueba cada cifra contra Gold, sin LLM, y rechaza lo que no tiene respaldo.
- **Secretos fuera del repo:** `.env` no se versiona y los agentes no lo tocan.
- **Usuario de solo lectura:** `pizarra-mcp` consulta Gold con un usuario de PostgreSQL sin permisos de escritura.
