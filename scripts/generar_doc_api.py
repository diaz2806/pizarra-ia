"""Genera `docs/api.md` desde el esquema OpenAPI de la API FastAPI.

Uso: `python scripts/generar_doc_api.py`

No levanta el servidor ni toca la base de datos: `app.openapi()` solo lee las rutas y los
modelos declarados. Un test (`tests/test_doc_api.py`) comprueba que `docs/api.md` está al día.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "docs" / "api.md"
METODOS = ("get", "post", "put", "patch", "delete")

if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


def _resolver(esquema, componentes):
    """Sigue un `$ref` hasta el esquema real (devuelve también su nombre)."""
    nombre = None
    while isinstance(esquema, dict) and "$ref" in esquema:
        nombre = esquema["$ref"].rsplit("/", 1)[-1]
        esquema = componentes.get(nombre, {})
    return nombre, esquema


def _tipo(esquema, componentes):
    """Describe un esquema en una línea corta (`entero`, `lista de X`, `objeto Y`...)."""
    if not esquema:
        return "cualquiera"
    if "$ref" in esquema:
        return f"`{esquema['$ref'].rsplit('/', 1)[-1]}`"
    for clave in ("anyOf", "oneOf"):
        if clave in esquema:
            return " o ".join(_tipo(e, componentes) for e in esquema[clave])
    tipo = esquema.get("type")
    if tipo == "array":
        return f"lista de {_tipo(esquema.get('items', {}), componentes)}"
    if tipo == "object":
        extra = esquema.get("additionalProperties")
        if isinstance(extra, dict) and extra:
            return f"objeto con valores {_tipo(extra, componentes)}"
        return "objeto"
    if tipo == "null":
        return "nulo"
    nombres = {"integer": "entero", "number": "número", "string": "texto", "boolean": "booleano"}
    texto = nombres.get(tipo, tipo or "cualquiera")
    if "enum" in esquema:
        texto += " (" + ", ".join(f"`{v}`" for v in esquema["enum"]) + ")"
    return texto


def _campos(esquema, componentes):
    """Líneas `- campo (tipo, obligatorio)` de un esquema objeto."""
    _, real = _resolver(esquema, componentes)
    propiedades = real.get("properties", {}) if isinstance(real, dict) else {}
    obligatorios = set(real.get("required", [])) if isinstance(real, dict) else set()
    lineas = []
    for nombre, prop in propiedades.items():
        marca = "obligatorio" if nombre in obligatorios else "opcional"
        lineas.append(f"- `{nombre}`: {_tipo(prop, componentes)} ({marca})")
    return lineas


def _contenido(contenido, componentes):
    """Líneas que describen un `content` de OpenAPI (cuerpo o respuesta)."""
    lineas = []
    for mime in sorted(contenido):
        esquema = contenido[mime].get("schema", {})
        lineas.append(f"- `{mime}`: {_tipo(esquema, componentes)}")
        lineas += ["  " + c for c in _campos(esquema, componentes)]
    return lineas


def _parametros(operacion, componentes):
    filas = []
    for parametro in operacion.get("parameters", []):
        _, parametro = _resolver(parametro, componentes)
        esquema = parametro.get("schema", {})
        obligatorio = "sí" if parametro.get("required") else "no"
        por_defecto = f"`{esquema['default']}`" if "default" in esquema else ""
        descripcion = (parametro.get("description") or "").replace("\n", " ")
        filas.append(
            f"| `{parametro['name']}` | {parametro['in']} | {_tipo(esquema, componentes)} "
            f"| {obligatorio} | {por_defecto} | {descripcion} |"
        )
    return filas


def _seccion(ruta, metodo, operacion, componentes):
    lineas = [f"## `{metodo.upper()} {ruta}`", ""]
    texto = (operacion.get("description") or operacion.get("summary") or "").strip()
    lineas += [texto if texto else "_Sin descripción._", ""]

    filas = _parametros(operacion, componentes)
    if filas:
        lineas += [
            "**Parámetros**",
            "",
            "| Nombre | En | Tipo | Obligatorio | Por defecto | Descripción |",
            "| --- | --- | --- | --- | --- | --- |",
            *filas,
            "",
        ]
    cuerpo = operacion.get("requestBody")
    if cuerpo:
        marca = "obligatorio" if cuerpo.get("required") else "opcional"
        lineas += [f"**Cuerpo** ({marca})", "", *_contenido(cuerpo.get("content", {}), componentes), ""]

    lineas += ["**Respuesta**", ""]
    for codigo in sorted(operacion.get("responses", {})):
        respuesta = operacion["responses"][codigo]
        if codigo == "422":
            lineas.append("- `422`: error de validación (`HTTPValidationError`)")
            continue
        descripcion = (respuesta.get("description") or "").strip()
        contenido = respuesta.get("content", {})
        if not contenido:
            lineas.append(f"- `{codigo}`: {descripcion}")
            continue
        lineas.append(f"- `{codigo}`: {descripcion}")
        lineas += ["  " + c for c in _contenido(contenido, componentes)]
    lineas.append("")
    return lineas


def generar(esquema=None):
    """Devuelve el Markdown de la API. Sin argumentos, lo saca de `app.openapi()`."""
    if esquema is None:
        from pizarra.api.app import app

        esquema = app.openapi()
    componentes = esquema.get("components", {}).get("schemas", {})
    info = esquema.get("info", {})
    lineas = [
        "# API de TacticFox (Pizarra IA)",
        "",
        "<!-- Generado por scripts/generar_doc_api.py: no lo edites a mano. -->",
        "",
        f"{info.get('title', 'API')} · versión {info.get('version', '?')}. "
        "Para regenerar este documento: `python scripts/generar_doc_api.py`.",
        "",
    ]
    for ruta in sorted(esquema.get("paths", {})):
        operaciones = esquema["paths"][ruta]
        for metodo in METODOS:
            if metodo in operaciones:
                lineas += _seccion(ruta, metodo, operaciones[metodo], componentes)
    return "\n".join(lineas).rstrip("\n") + "\n"


def main(argumentos=None):
    import argparse

    argparse.ArgumentParser(description=__doc__).parse_args(argumentos)  # --help sin escribir
    DESTINO.write_text(generar(), encoding="utf-8", newline="\n")
    print(f"Escrito {DESTINO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
