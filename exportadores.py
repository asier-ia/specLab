"""Exportaciones deterministas desde datos validados: no requieren un LLM.

El formato Markdown reproduce los ejemplos de Ejemplo_conversacion/
(PRD.md y docu_tech.md).
"""
from esquemas import PRD, DocumentoTecnico


def _celda(texto: str) -> str:
    """Deja un texto en una sola línea y escapa «|» para no romper la tabla."""
    return " ".join(texto.split()).replace("|", "\\|")


def _vinetas(elementos: list[str]) -> list[str]:
    """Convierte una lista en viñetas. Si está vacía, lo indica en lugar de dejar un hueco."""
    if not elementos:
        return ["- Ninguno."]
    return [f"- {elemento.strip()}" for elemento in elementos]


def prd_a_markdown(prd: PRD) -> str:
    lineas = [
        "# PRD", "",
        "## 1. Introducción", "", prd.introduccion.strip(), "",
        "## 2. Objetivos de la aplicación", "", *_vinetas(prd.objetivos), "",
        "## 3. Casos de uso", "",
        "| Identificador | Nombre | Actor | Descripción |",
        "|---|---|---|---|",
    ]
    for caso in prd.casos_uso:
        lineas.append(f"| {_celda(caso.identificador)} | {_celda(caso.nombre)} | "
                      f"{_celda(caso.actor)} | {_celda(caso.descripcion)} |")

    lineas += ["", "## 4. Historias de usuario"]
    for historia in prd.historias_usuario:
        # rstrip(".") evita «CU-01..» si el modelo ya escribe el punto.
        caso_uso = historia.caso_uso_asociado.strip().rstrip(".")
        lineas += [
            "", f"### {historia.identificador}. {historia.titulo}", "",
            f"**Caso de uso asociado:** {caso_uso}.", "",
            historia.enunciado.strip(), "",
            "**Criterios de aceptación**", "", *_vinetas(historia.criterios_aceptacion),
        ]

    # Sección añadida a la plantilla: solo aparece si queda algo sin definir.
    if prd.aspectos_pendientes:
        lineas += ["", "## 5. Aspectos pendientes", "", *_vinetas(prd.aspectos_pendientes)]
    return "\n".join(lineas) + "\n"


def documento_tecnico_a_markdown(documento: DocumentoTecnico) -> str:
    lineas = [
        "# Documento técnico", "",
        "## 1. Contexto y restricciones", "", documento.contexto_restricciones.strip(), "",
        "## 2. Tecnologías seleccionadas",
    ]
    for tecnologia in documento.tecnologias:
        lineas += [
            "", f"### {tecnologia.nombre}", "",
            f"**Estado:** {tecnologia.estado}.", "",
            f"**Función:** {tecnologia.funcion.strip()}", "",
            f"**Justificación:** {tecnologia.justificacion.strip()}",
        ]

    lineas += [
        "", "## 3. Organización e integración de componentes", "",
        documento.organizacion_integracion.strip(), "",
        "## 4. Reglas de desarrollo", "", *_vinetas(documento.reglas_desarrollo), "",
        "## 5. Fuentes y decisiones pendientes", "",
    ]
    if documento.fuentes:
        lineas += [f"- **{fuente.fuente}:** {fuente.uso.strip()}" for fuente in documento.fuentes]
    else:
        lineas.append("- No se ha utilizado ninguna fuente del corpus.")
    lineas += ["", "**Decisiones pendientes**", "", *_vinetas(documento.decisiones_pendientes)]
    return "\n".join(lineas) + "\n"


def historias_a_csv(prd) -> str:
    """Ampliación opcional (CSV para Jira): no implementada en esta entrega."""
    pass
