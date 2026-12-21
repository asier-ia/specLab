"""Estructuras de los dos documentos que genera SpecLab.

Las clases internas describen sus elementos. Los campos son obligatorios;
Pydantic comprueba los tipos, pero no la corrección del contenido generado.

Las descripciones de Field viajan al modelo dentro del esquema de salida
estructurada: le dicen qué debe escribir en cada campo.
"""
from typing import Literal

from pydantic import BaseModel, Field


class PRD(BaseModel):
    """Documento de requisitos del producto."""

    class CasoUso(BaseModel):
        identificador: str = Field(description="Identificador consecutivo: CU-01, CU-02...")
        nombre: str = Field(description="Nombre breve del caso de uso.")
        actor: str = Field(description="Tipo de usuario que realiza el caso de uso.")
        descripcion: str = Field(description="Qué hace el actor, en una o dos frases.")

    class HistoriaUsuario(BaseModel):
        identificador: str = Field(description="Identificador consecutivo: HU-01, HU-02...")
        titulo: str = Field(description="Título breve de la historia.")
        caso_uso_asociado: str = Field(
            description="Identificador de un caso de uso existente, p. ej. CU-01.")
        enunciado: str = Field(
            description="Una frase: «Como [tipo de usuario], quiero [acción], para [beneficio].»")
        criterios_aceptacion: list[str] = Field(description="Criterios de aceptación verificables.")

    introduccion: str = Field(
        description="Descripción breve de la aplicación, su finalidad y sus destinatarios.")
    objetivos: list[str] = Field(description="Resultados que se pretende conseguir.")
    casos_uso: list[CasoUso] = Field(description="Conjunto reducido de casos de uso.")
    historias_usuario: list[HistoriaUsuario] = Field(
        description="Historias de usuario, cada una ligada a un caso de uso.")
    # Añadido a la plantilla: el enunciado pide señalar lo que sigue sin definirse
    # en lugar de presentarlo como decisión confirmada.
    aspectos_pendientes: list[str] = Field(
        description="Aspectos que el usuario aún no ha definido. Lista vacía si no queda ninguno.")


class DocumentoTecnico(BaseModel):
    """Tecnologías y criterios de desarrollo propuestos para el producto."""

    class TecnologiaSeleccionada(BaseModel):
        nombre: str = Field(description="Nombre de la tecnología.")
        funcion: str = Field(description="Función que cumple en el producto.")
        justificacion: str = Field(description="Por qué se elige, apoyándose en el PRD y el corpus.")
        # Tipo cerrado: el modelo solo puede usar estos tres valores. Así se
        # distinguen las decisiones confirmadas de las propuestas.
        estado: Literal["confirmada", "propuesta", "pendiente"] = Field(
            description="confirmada: la ha elegido el usuario; propuesta: la sugiere el "
                        "asistente; pendiente: falta decidirla.")

    class FuenteTecnica(BaseModel):
        fuente: str = Field(
            description="Ruta del documento del corpus tal como aparece en el contexto, "
                        "p. ej. 02_backend/flask.md.")
        uso: str = Field(description="Qué información se ha tomado de esa fuente.")

    contexto_restricciones: str = Field(
        description="Contexto del producto y restricciones técnicas expresadas por el usuario.")
    tecnologias: list[TecnologiaSeleccionada] = Field(
        description="Tecnologías seleccionadas, cada una con su estado.")
    organizacion_integracion: str = Field(
        description="Cómo se organizan e integran los componentes.")
    reglas_desarrollo: list[str] = Field(
        description="Reglas o recomendaciones de desarrollo aplicables.")
    fuentes: list[FuenteTecnica] = Field(
        description="Documentos del corpus utilizados. Solo los que aparecen en el contexto.")
    decisiones_pendientes: list[str] = Field(
        description="Cuestiones sin decidir, incluidas las que el corpus no cubre.")
