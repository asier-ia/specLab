from pathlib import Path

DIRECTORIO = Path(__file__).resolve().parent
CORPUS_PATH = DIRECTORIO / "corpus"
CHROMA_DB_PATH = DIRECTORIO / "chroma_db"
# Hay una colección por proveedor (speclab_openai, speclab_gemini) porque sus
# embeddings tienen dimensiones distintas y no se pueden mezclar.
COLLECTION_NAME = "speclab"

# Proveedores disponibles. Para cada uno: modelos de chat que se ofrecen en la
# barra lateral (el primero es el predeterminado) y modelo de embeddings.
# La API key no está aquí: se escribe en la barra lateral de la aplicación.
# Si un proveedor retira un modelo, basta con cambiar su nombre en esta lista.
PROVEEDORES = {
    "OpenAI": {
        "modelos": ["gpt-5.4-mini", "gpt-5.4-nano", "gpt-4.1-mini"],
        "embeddings": "text-embedding-3-small",
    },
    "Gemini": {
        "modelos": ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-pro-latest"],
        "embeddings": "gemini-embedding-001",
    },
}

TEMPERATURE = 0.2
# Documentos que devuelve la única consulta al corpus (cada uno es una ficha entera).
SEARCH_K = 5
BATCH_SIZE = 16
