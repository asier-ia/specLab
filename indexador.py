"""Lee cada Markdown del corpus y lo indexa como un documento en ChromaDB.

La preparación de la base documental está separada de la interfaz, pero no hay
que ejecutarla a mano: la aplicación llama a indexar() la primera vez que se
genera el documento técnico con cada proveedor, con la API key escrita en la
barra lateral. Así ninguna clave pasa por la terminal ni por un fichero.

Cada ficha se indexa entera, sin fragmentar: ocupa unos 1.000 tokens, por
debajo del límite de entrada de los dos modelos de embeddings, y trata una
sola tecnología.
"""
from langchain_core.documents import Document

from config import BATCH_SIZE, CORPUS_PATH
from rag import abrir_coleccion, crear_embeddings


def cargar_documentos() -> list[Document]:
    """Crea un Document por fichero, con su procedencia en los metadatos."""
    archivos = sorted(CORPUS_PATH.rglob("*.md"))
    if not archivos:
        raise ValueError(f"No hay documentos Markdown en {CORPUS_PATH}")

    documentos = []
    for archivo in archivos:
        texto = archivo.read_text(encoding="utf-8")
        documentos.append(Document(
            page_content=texto,
            metadata={
                # Ruta relativa al corpus: es lo que se cita como fuente,
                # p. ej. «02_backend/flask.md».
                "fuente": archivo.relative_to(CORPUS_PATH).as_posix(),
                # Primera línea del fichero: «# Flask» -> «Flask».
                "titulo": texto.splitlines()[0].lstrip("#").strip(),
                "area": archivo.parent.name,
            }))
    return documentos


def indexar(proveedor: str, api_key: str) -> int:
    """Indexa el corpus en la colección del proveedor y devuelve cuántas fichas guardó."""
    # 1. Cargamos un documento por Markdown, sin fragmentación.
    documentos = cargar_documentos()

    # 2. Configuramos los embeddings y los probamos ANTES de tocar la base: con una
    #    clave mala falla aquí y la colección anterior queda intacta.
    embeddings = crear_embeddings(proveedor, api_key)
    embeddings.embed_query("prueba")
    # Vaciamos la colección si ya existía, para que no queden documentos de un corpus anterior.
    coleccion = abrir_coleccion(proveedor, embeddings)
    coleccion.reset_collection()

    # 3. Indexamos en lotes. El id es la ruta del fichero: si se reindexa, no se duplica.
    for inicio in range(0, len(documentos), BATCH_SIZE):
        lote = documentos[inicio:inicio + BATCH_SIZE]
        coleccion.add_documents(lote, ids=[documento.metadata["fuente"] for documento in lote])

    # 4. Comprobamos que se ha guardado todo.
    guardados = len(coleccion.get(include=[])["ids"])
    if guardados != len(documentos):
        raise RuntimeError(f"El índice está incompleto ({guardados} de {len(documentos)} fichas).")
    return guardados
