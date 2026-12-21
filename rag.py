"""Recuperación de documentación técnica desde ChromaDB.

La aplicación solo llama a este módulo al generar o actualizar el documento
técnico; la conversación nunca consulta el corpus.
"""
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_openai import OpenAIEmbeddings

from config import CHROMA_DB_PATH, COLLECTION_NAME, CORPUS_PATH, PROVEEDORES, SEARCH_K

# Los embeddings de Gemini admiten como máximo 2.048 tokens de entrada. Se
# recorta la consulta a unos 6.000 caracteres (unos 1.300 tokens) para no pasarse.
MAX_CARACTERES_CONSULTA = 6000


def crear_embeddings(proveedor: str, api_key: str) -> Embeddings:
    """Crea el modelo de embeddings del proveedor (el mismo al indexar y al consultar)."""
    modelo = PROVEEDORES[proveedor]["embeddings"]
    if proveedor == "OpenAI":
        return OpenAIEmbeddings(model=modelo, api_key=api_key)
    return GoogleGenerativeAIEmbeddings(model=modelo, google_api_key=api_key)


def nombre_coleccion(proveedor: str) -> str:
    """Una colección por proveedor: speclab_openai o speclab_gemini.

    Sus vectores tienen dimensiones distintas (1.536 en OpenAI, 3.072 en Gemini)
    y no se pueden comparar entre sí.
    """
    return f"{COLLECTION_NAME}_{proveedor.lower()}"


def abrir_coleccion(proveedor: str, embeddings: Embeddings) -> Chroma:
    """Abre (o crea) la colección del proveedor en el directorio persistente."""
    return Chroma(
        collection_name=nombre_coleccion(proveedor),
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DB_PATH),
        # Distancia coseno: 0 = mismo significado; cuanto mayor, menos parecido.
        collection_metadata={"hnsw:space": "cosine"},
    )


def base_indexada(proveedor: str, api_key: str) -> bool:
    """Indica si la colección del proveedor tiene todas las fichas del corpus.

    No llama a la API: solo cuenta lo guardado. Si falta alguna ficha (por ejemplo,
    porque un indexado anterior se cortó), se considera sin indexar.
    """
    # Se comprueba antes de abrir: Chroma crearía una base vacía sin avisar.
    if not CHROMA_DB_PATH.exists():
        return False
    coleccion = abrir_coleccion(proveedor, crear_embeddings(proveedor, api_key))
    return len(coleccion.get(include=[])["ids"]) == len(list(CORPUS_PATH.rglob("*.md")))


def construir_consulta(mensajes: list[dict], preferencias: list[str],
                       introduccion_prd: str) -> str:
    """Una sola consulta al corpus, con lo más concreto que haya:

    1. El último resumen técnico del asistente («Decisiones confirmadas: ...»):
       nombra las tecnologías elegidas y no las opciones que se descartaron.
    2. Si no hay resumen, las preguntas y respuestas de la fase técnica.
    3. Si tampoco hay, la introducción del PRD (de qué trata el producto).
    """
    resumenes = [mensaje["contenido"] for mensaje in mensajes
                 if mensaje["rol"] == "assistant"
                 and "decisiones confirmadas" in mensaje["contenido"].lower()]
    if resumenes:
        consulta = resumenes[-1]
    elif preferencias:
        consulta = "\n".join(preferencias)
    else:
        consulta = introduccion_prd
    # Si es demasiado larga se conserva el final, que es lo más reciente.
    return consulta[-MAX_CARACTERES_CONSULTA:]


def recuperar_documentos(consulta: str, proveedor: str, api_key: str,
                         k: int = SEARCH_K) -> list[dict]:
    """Devuelve los k documentos del corpus más parecidos a la consulta.

    Cada resultado lleva su procedencia (fuente y título) y su distancia.
    Lanza FileNotFoundError si la base documental no existe o está vacía. La
    aplicación indexa antes de llamar a esta función, así que solo pasaría si
    alguien borra la base a mitad de la sesión.
    """
    aviso = "Vuelve a pulsar «Generar documento técnico» para indexar el corpus."
    # Se comprueba antes de abrir: Chroma crearía una base vacía sin avisar.
    if not CHROMA_DB_PATH.exists():
        raise FileNotFoundError(f"No existe la base documental ({CHROMA_DB_PATH.name}/). {aviso}")
    coleccion = abrir_coleccion(proveedor, crear_embeddings(proveedor, api_key))
    if not coleccion.get(limit=1)["ids"]:
        raise FileNotFoundError(f"La base documental de {proveedor} está vacía. {aviso}")

    resultados = coleccion.similarity_search_with_score(consulta, k=k)
    return [{"fuente": documento.metadata["fuente"],
             "titulo": documento.metadata["titulo"],
             "distancia": round(distancia, 3),
             "texto": documento.page_content}
            for documento, distancia in resultados]


def formatear_contexto(documentos: list[dict]) -> str:
    """Une los documentos recuperados para el prompt, cada uno con su procedencia."""
    return "\n\n".join(f"[Fuente: {documento['fuente']}]\n{documento['texto']}"
                       for documento in documentos)
