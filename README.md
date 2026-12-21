# 101_SpecLab

Asistente que convierte una idea de software, aunque sea vaga, en dos documentos descargables en Markdown: un **PRD** y un **documento técnico**.

**Aplicación desplegada:** https://speclab-asieria.streamlit.app/

## Uso

1. En la barra lateral, elige el proveedor (OpenAI o Gemini) y el modelo, y escribe la API key. La clave solo se usa durante la sesión y no se guarda.
2. Describe la idea en el chat. El asistente hace una pregunta cada vez, con opciones A), B) y C).
3. Pulsa **Generar PRD**. Las correcciones posteriores se incorporan con **Actualizar PRD**.
4. Indica las preferencias técnicas y pulsa **Generar documento técnico**.
5. Descarga `PRD.md` y `docu_tech.md`. La pestaña **Fuentes (RAG)** muestra la consulta al corpus y las fichas recuperadas.

## Cómo funciona

- **Tecnologías:** Python, Streamlit, LangChain, Pydantic y ChromaDB, con OpenAI o Gemini.
- **Conversación:** un único asistente y un único hilo por sesión. Python controla las fases; no hay agentes ni LangGraph.
- **Generación estructurada:** el PRD y el documento técnico se generan con salida estructurada validada con Pydantic. Si la respuesta no es válida, se informa del error y se conserva la última versión válida.
- **RAG selectivo:** el corpus solo se consulta al generar o actualizar el documento técnico. Se hace una consulta a ChromaDB, que devuelve las 5 fichas más parecidas con su ruta. Las fuentes citadas que no se han recuperado se descartan.
- **Indexado:** la primera vez que se usa cada proveedor, la aplicación indexa las 46 fichas de `corpus/`, una por documento, con la API key introducida.

## Estructura

| Fichero | Contenido |
|---|---|
| `app.py` | Interfaz Streamlit: estado de la sesión, chat, generación y descargas. |
| `cadenas.py`, `prompts.py` | Cadenas de LangChain y sus instrucciones. |
| `esquemas.py` | Modelos Pydantic `PRD` y `DocumentoTecnico`. |
| `exportadores.py` | Conversión de los documentos validados a Markdown. |
| `indexador.py`, `rag.py` | Indexado del corpus y recuperación desde ChromaDB. |
| `config.py` | Proveedores, modelos y parámetros. |
| `aspecto/`, `.streamlit/` | Estilos y tema de la interfaz. |
| `corpus/` | 46 fichas técnicas en Markdown. |

## Ejecución en local

Requiere Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Alcance

Incluye la parte obligatoria del laboratorio. No incluye la exportación opcional de historias a CSV.
