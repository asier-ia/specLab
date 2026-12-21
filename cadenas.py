"""Cadenas de LangChain del único asistente de SpecLab.

Cada cadena es «prompt | modelo». Python decide qué cadena se ejecuta en cada
momento: no hay agentes ni herramientas que el modelo pueda invocar por su cuenta.
"""
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from esquemas import PRD, DocumentoTecnico
from prompts import (CONVERSACION_PRODUCTO_PROMPT, CONVERSACION_TECNICA_PROMPT,
                     DOCUMENTO_TECNICO_PROMPT, PRD_PROMPT)


def crear_llm(proveedor: str, modelo: str, api_key: str, temperatura: float) -> BaseChatModel:
    """Crea el modelo de chat del proveedor elegido en la barra lateral."""
    if proveedor == "OpenAI":
        return ChatOpenAI(model=modelo, api_key=api_key, temperature=temperatura)
    # Por defecto Gemini hace 6 intentos y un error de cuota tarda ~35 s en mostrarse.
    # max_retries=2 significa un intento y un reintento (1 sería ninguno).
    return ChatGoogleGenerativeAI(model=modelo, google_api_key=api_key,
                                  temperature=temperatura, max_retries=2)


def a_mensajes_langchain(mensajes: list[dict]) -> list[BaseMessage]:
    """Convierte el historial guardado en session_state en mensajes de LangChain.

    - Se saltan los mensajes del asistente anteriores al primer mensaje del usuario
      (el saludo fijo de la interfaz): así el historial empieza por el usuario.
    - Los mensajes seguidos del mismo rol se unen en uno, porque algunos
      proveedores exigen que usuario y asistente se alternen.
    """
    resultado: list[BaseMessage] = []
    for mensaje in mensajes:
        clase = HumanMessage if mensaje["rol"] == "user" else AIMessage
        if not resultado and clase is AIMessage:
            continue
        if resultado and type(resultado[-1]) is clase:
            resultado[-1] = clase(content=f"{resultado[-1].content}\n\n{mensaje['contenido']}")
        else:
            resultado.append(clase(content=mensaje["contenido"]))
    return resultado


def responder_conversacion(mensaje: str, historial: list[BaseMessage], fase: str,
                           llm: BaseChatModel, prd_markdown: str | None = None) -> str:
    """Ejecuta la cadena de conversación adecuada para la fase controlada por Python.

    En la fase técnica, el prompt recibe además el PRD vigente para que las
    preguntas técnicas partan de lo ya acordado.
    """
    if fase == "producto":
        cadena = CONVERSACION_PRODUCTO_PROMPT | llm
        entrada = {"historial": historial, "mensaje": mensaje}
    else:
        cadena = CONVERSACION_TECNICA_PROMPT | llm
        entrada = {"historial": historial, "mensaje": mensaje, "prd": prd_markdown}
    respuesta = cadena.invoke(entrada)
    texto = str(respuesta.text)
    # Gemini devuelve un texto vacío si bloquea o corta la respuesta: se trata como
    # un error para no guardar una burbuja vacía en el historial.
    if not texto.strip():
        raise ValueError("El modelo ha devuelto una respuesta vacía.")
    return texto


def generar_prd(historial: list[BaseMessage], llm: BaseChatModel,
                prd_anterior: str | None = None) -> PRD:
    """Genera el PRD a partir de la conversación o actualiza el anterior con las correcciones.

    with_structured_output(PRD) envía al modelo el esquema de la clase y valida la
    respuesta con Pydantic. Si no es válida lanza una excepción, y app.py conserva
    la última versión válida.
    """
    cadena = PRD_PROMPT | llm.with_structured_output(PRD)
    prd = cadena.invoke({"historial": historial,
                         "prd_anterior": prd_anterior or "Todavía no hay ningún PRD."})
    if prd is None:  # algunos proveedores devuelven None en vez de lanzar un error
        raise ValueError("El modelo no ha devuelto ningún PRD.")
    return prd


def generar_documento_tecnico(historial: list[BaseMessage], llm: BaseChatModel,
                              prd_markdown: str, preferencias: str, contexto: str,
                              fuentes_recuperadas: list[str],
                              documento_anterior: str | None = None
                              ) -> tuple[DocumentoTecnico, list[str]]:
    """Genera o actualiza el documento técnico.

    Recibe el historial (preferencias y restricciones de las dos fases), el PRD,
    las preferencias técnicas, el contexto recuperado del corpus y, si existe,
    el documento anterior para conservar lo que no haya cambiado.
    Después comprueba que cada fuente citada esté entre las recuperadas: las demás
    se eliminan y se devuelven aparte para avisar al usuario.
    """
    cadena = DOCUMENTO_TECNICO_PROMPT | llm.with_structured_output(DocumentoTecnico)
    documento = cadena.invoke({
        "historial": historial,
        "prd": prd_markdown,
        "preferencias": preferencias,
        "documento_anterior": documento_anterior or "Todavía no hay ningún documento técnico.",
        "contexto": contexto})
    if documento is None:
        raise ValueError("El modelo no ha devuelto ningún documento técnico.")

    validas, descartadas = [], []
    for fuente in documento.fuentes:
        # Tolera variaciones de formato como «corpus/02_backend/flask.md» o comillas.
        fuente.fuente = fuente.fuente.strip().strip("`").removeprefix("corpus/")
        if fuente.fuente in fuentes_recuperadas:
            validas.append(fuente)
        else:
            descartadas.append(fuente)
    documento.fuentes = validas
    return documento, [fuente.fuente for fuente in descartadas]
