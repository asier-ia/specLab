"""Interfaz Streamlit de SpecLab: estado de la sesión, chat y acciones.

Python controla el flujo. La fase («producto» o «tecnica») se guarda en
st.session_state y solo la cambia accion_generar_prd(), la primera vez que se
genera el PRD. El RAG solo se consulta en accion_generar_documento_tecnico().
"""
import base64
from pathlib import Path

import streamlit as st
from langchain_core.exceptions import OutputParserException
from pydantic import ValidationError

from cadenas import (a_mensajes_langchain, crear_llm, generar_documento_tecnico,
                     generar_prd, responder_conversacion)
from config import PROVEEDORES, TEMPERATURE
from exportadores import documento_tecnico_a_markdown, prd_a_markdown
from indexador import indexar
from rag import base_indexada, construir_consulta, formatear_contexto, recuperar_documentos

# Aspecto (carpeta aspecto/): estilos, imágenes de la brújula y el script que gira la aguja.
ASPECTO = Path(__file__).parent / "aspecto"
ESTILOS = ASPECTO / "estilos.css"
AVATARES = {"user": ":material/person:", "assistant": ":material/explore:"}
PASOS = ["Idea", "PRD", "Preferencias técnicas", "Documento técnico"]

st.set_page_config(page_title="101_SpecLab", page_icon="🧭", layout="wide")
# Un .css pasado como Path se inyecta en <style> sin ocupar espacio en la página.
st.html(ESTILOS)


def iniciar_estado() -> None:
    """Inicializa la información que vive solo durante esta sesión de Streamlit."""
    valores = {
        "mensajes": [{
            "rol": "assistant",
            "contenido": "Soy SpecLab, tu asistente para definir productos de software. Cuéntame qué aplicación quieres crear.",
            "fase": "producto"}],
        "fase": "producto",
        "preferencias_tecnicas": [],
        "prd": None,
        "prd_markdown": None,
        "version_prd": 0,
        "documento_tecnico": None,
        "documento_tecnico_markdown": None,
        "version_documento_tecnico": 0,
        "fuentes_recuperadas": [],
        "consulta_rag": None,
        "consultas_rag": 0,
        "documento_tecnico_pendiente": False,
        "error": None,
        "aviso": None,
        "mensaje_exito": None}
    for clave, valor in valores.items():
        st.session_state.setdefault(clave, valor)


def agregar_mensaje(rol: str, contenido: str) -> None:
    """Añade un mensaje al único hilo de la sesión, anotando la fase en la que se escribió."""
    st.session_state.mensajes.append(
        {"rol": rol, "contenido": contenido, "fase": st.session_state.fase})


def mostrar_avisos() -> None:
    """Muestra el resultado de la última acción una sola vez y lo borra para el siguiente rerun."""
    if st.session_state.error:
        st.error(st.session_state.error)
        st.session_state.error = None
    if st.session_state.aviso:
        st.warning(st.session_state.aviso)
        st.session_state.aviso = None
    if st.session_state.mensaje_exito:
        st.success(st.session_state.mensaje_exito)
        st.session_state.mensaje_exito = None


def resumir_error(error: Exception) -> str:
    """Tipo y detalle del error en una sola línea corta.

    Con Gemini, el detalle útil (qué campo falla) está en la causa del error.
    """
    detalle = " ".join(str(error.__cause__ or error).split())[:300]
    return f"{type(error).__name__}: {detalle}"


def describir_error(documento: str, error: Exception, hay_version: bool) -> str:
    """Explica por qué ha fallado una generación. La versión anterior nunca se sustituye."""
    if hay_version:
        final = "Se conserva la última versión válida; puedes volver a intentarlo."
    else:
        final = "Puedes volver a intentarlo."
    # Salida que no cumple el esquema: Pydantic (OpenAI), el parser (Gemini) o una
    # salida vacía (ValueError de cadenas.py).
    if isinstance(error, (ValidationError, OutputParserException, ValueError)):
        return (f"La respuesta del modelo no cumple el esquema del {documento} "
                f"({resumir_error(error)}). {final}")
    return (f"No se ha podido generar el {documento}: el proveedor ha fallado "
            f"({resumir_error(error)}). {final}")


def accion_generar_prd(llm) -> None:
    """Genera o actualiza el PRD. Solo sustituye el guardado si el nuevo es válido."""
    es_actualizacion = st.session_state.prd is not None
    historial = a_mensajes_langchain(st.session_state.mensajes)
    try:
        prd = generar_prd(historial, llm, st.session_state.prd_markdown)
    except Exception as error:
        st.session_state.error = describir_error("PRD", error, es_actualizacion)
        return

    # Salida válida: se guarda como objeto Pydantic y como Markdown.
    st.session_state.prd = prd
    st.session_state.prd_markdown = prd_a_markdown(prd)
    st.session_state.version_prd += 1
    version = st.session_state.version_prd
    # Si el PRD cambia, el documento técnico generado a partir del anterior queda pendiente.
    if st.session_state.documento_tecnico is not None:
        st.session_state.documento_tecnico_pendiente = True

    if es_actualizacion:
        agregar_mensaje("assistant", f"He actualizado `PRD.md` (versión {version}) con las "
                        "correcciones de la conversación.")
    else:
        # Python cambia de fase: a partir de aquí se usa la cadena de conversación técnica.
        st.session_state.fase = "tecnica"
        agregar_mensaje("assistant", f"He generado `PRD.md` (versión {version}). Puedes "
                        "revisarlo en el panel de documentos y corregirlo cuando quieras con "
                        "«Actualizar PRD».\n\nAhora definamos el documento técnico: ¿tienes "
                        "preferencias o restricciones tecnológicas (lenguaje, frameworks, base "
                        "de datos, despliegue)?")
    st.session_state.mensaje_exito = f"PRD versión {version} generado y validado."


def accion_generar_documento_tecnico(llm, proveedor: str, api_key: str) -> None:
    """Consulta el RAG y genera o actualiza el documento técnico.

    Es el ÚNICO lugar de la aplicación donde se consulta el corpus: hace falta
    conocimiento técnico para justificar las tecnologías. La conversación no lo usa.
    """
    # La primera vez con cada proveedor, se indexa el corpus con la API key de la
    # barra lateral: no hay que ejecutar nada aparte ni guardar la clave en ningún sitio.
    fichas_indexadas = 0
    try:
        if not base_indexada(proveedor, api_key):
            with st.spinner(f"Primera vez con {proveedor}: indexando el corpus en ChromaDB…"):
                fichas_indexadas = indexar(proveedor, api_key)
    except Exception as error:
        st.session_state.error = (f"No se ha podido indexar el corpus con {proveedor} "
                                  f"({resumir_error(error)}). Comprueba la API key y vuelve "
                                  "a intentarlo; no se ha perdido nada.")
        return

    preferencias = st.session_state.preferencias_tecnicas
    try:
        # Una sola consulta (ver rag.construir_consulta) que devuelve k fichas del corpus.
        consulta = construir_consulta(st.session_state.mensajes, preferencias,
                                      st.session_state.prd.introduccion)
        fichas = recuperar_documentos(consulta, proveedor, api_key)
        st.session_state.consultas_rag += 1
        documento, descartadas = generar_documento_tecnico(
            historial=a_mensajes_langchain(st.session_state.mensajes),
            llm=llm,
            prd_markdown=st.session_state.prd_markdown,
            preferencias=("\n\n".join(preferencias)
                          or "El usuario no ha expresado preferencias técnicas."),
            contexto=formatear_contexto(fichas),
            fuentes_recuperadas=[ficha["fuente"] for ficha in fichas],
            documento_anterior=st.session_state.documento_tecnico_markdown)
    except FileNotFoundError as error:  # base documental inexistente o vacía
        st.session_state.error = str(error)
        return
    except Exception as error:
        hay_version = st.session_state.documento_tecnico is not None
        st.session_state.error = describir_error("documento técnico", error, hay_version)
        return

    # Salida válida: se guardan el documento y las fichas con las que se generó.
    st.session_state.documento_tecnico = documento
    st.session_state.documento_tecnico_markdown = documento_tecnico_a_markdown(documento)
    st.session_state.version_documento_tecnico += 1
    st.session_state.documento_tecnico_pendiente = False
    st.session_state.consulta_rag = consulta
    st.session_state.fuentes_recuperadas = [
        {"fuente": ficha["fuente"], "titulo": ficha["titulo"], "distancia": ficha["distancia"]}
        for ficha in fichas]

    version = st.session_state.version_documento_tecnico
    indexado = (f"He indexado el corpus en ChromaDB ({fichas_indexadas} fichas, con "
                f"embeddings de {proveedor}). " if fichas_indexadas else "")
    agregar_mensaje("assistant", f"{indexado}He generado `docu_tech.md` (versión {version}) "
                    f"con {len(fichas)} fichas del corpus.")
    st.session_state.mensaje_exito = f"Documento técnico versión {version} generado y validado."
    if descartadas:
        # Aviso, no error: el documento es válido, solo se han quitado esas fuentes.
        st.session_state.aviso = ("Se han eliminado fuentes que el modelo citó sin haberlas "
                                  f"recuperado del corpus: {', '.join(descartadas)}.")


# ---------------------------------------------------------------------------
# Piezas de la interfaz (solo muestran el estado; no llaman al modelo).
# ---------------------------------------------------------------------------


def pasos_completados() -> int:
    """Cuántos pasos del flujo (PASOS) están hechos, según el estado de la sesión."""
    if st.session_state.documento_tecnico is not None:
        # Si hay información nueva, el documento técnico vuelve a ser el paso actual.
        return 3 if st.session_state.documento_tecnico_pendiente else 4
    if st.session_state.prd is not None:
        return 2
    return 0


def imagen_svg(nombre: str) -> str:
    """Devuelve un SVG de aspecto/ como data URI para usarlo en <img src>.

    st.html elimina las etiquetas <svg> incrustadas, pero sí admite imágenes.
    """
    contenido = base64.b64encode((ASPECTO / nombre).read_bytes()).decode()
    return f"data:image/svg+xml;base64,{contenido}"


def mostrar_cabecera() -> None:
    """Brújula, título y ruta de pasos en HTML.

    Los estilos están en aspecto/estilos.css y aspecto/brujula.js gira la aguja
    hacia el paso actual.
    """
    completados = pasos_completados()
    pasos_html = ""
    for numero, nombre in enumerate(PASOS, start=1):
        if numero <= completados:
            clase, marca = "hecho", "✓"
        elif numero == completados + 1:
            clase, marca = "actual", str(numero)
        else:
            clase, marca = "", str(numero)
        pasos_html += (f'<li class="paso {clase}"><span class="marca">{marca}</span>'
                       f'<span>{nombre}</span></li>')
    # unsafe_allow_javascript: hace falta para ejecutar brujula.js. Es seguro porque el
    # HTML solo contiene ficheros del proyecto y textos fijos, nunca texto del usuario
    # ni del modelo.
    st.html(f"""
        <header class="cabecera">
          <div class="brujula" aria-hidden="true">
            <img class="esfera" src="{imagen_svg('brujula.svg')}" alt="">
            <img class="aguja" src="{imagen_svg('aguja.svg')}" alt="">
          </div>
          <div class="titulo">
            <h1>101_SpecLab</h1>
            <p>De una idea vaga a un PRD y un documento técnico, paso a paso.</p>
            <ol class="ruta" aria-label="Pasos del flujo">{pasos_html}</ol>
          </div>
        </header>
        <script>{(ASPECTO / "brujula.js").read_text(encoding="utf-8")}</script>""",
            unsafe_allow_javascript=True)


def mostrar_documento(markdown: str | None, version: int, nombre_fichero: str,
                      clave: str, texto_vacio: str) -> None:
    """Muestra la última versión válida de un documento y el botón para descargarla."""
    if not markdown:
        st.caption(texto_vacio)
        return
    columna_version, columna_descarga = st.columns(2, vertical_alignment="center")
    with columna_version:
        st.badge(f"Versión {version}", icon=":material/verified:", color="green")
    with columna_descarga:
        # Se descarga lo guardado en session_state, es decir, la última versión
        # válida, sin volver a llamar al modelo. on_click="ignore": no reejecuta la app.
        st.download_button(f"Descargar {nombre_fichero}", data=markdown,
                           file_name=nombre_fichero, mime="text/markdown",
                           icon=":material/download:", on_click="ignore",
                           width="stretch", key=f"descargar_{clave}")
    with st.container(height=470, border=True, key=f"documento_{clave}"):
        st.markdown(markdown)


def mostrar_fuentes() -> None:
    """Evidencia del RAG: cuántas veces se ha consultado, con qué consulta y qué devolvió."""
    st.metric("Consultas al corpus en esta sesión", st.session_state.consultas_rag,
              help="Solo se consulta al generar o actualizar el documento técnico. "
                   "Cuenta también las consultas de generaciones que después fallaron.")
    if st.session_state.consulta_rag is None:
        st.caption("Todavía no se ha consultado el corpus: se consulta al pulsar "
                   "«Generar documento técnico».")
        return

    st.markdown("**Última consulta**")
    st.code(st.session_state.consulta_rag, language=None, wrap_lines=True)

    st.markdown("**Fichas recuperadas**, de la más a la menos parecida "
                "(distancia coseno: cuanto menor, más parecida a la consulta)")
    citadas = [fuente.fuente for fuente in st.session_state.documento_tecnico.fuentes]
    lineas = []
    for numero, ficha in enumerate(st.session_state.fuentes_recuperadas, start=1):
        uso = "citada en el documento" if ficha["fuente"] in citadas else "no citada"
        lineas.append(f"{numero}. **{ficha['titulo']}** · distancia {ficha['distancia']:.3f} "
                      f"· {uso}  \n   `{ficha['fuente']}`")
    st.markdown("\n".join(lineas))


iniciar_estado()
mostrar_cabecera()

# ---------------------------------------------------------------------------
# Barra lateral: proveedor, modelo y clave.
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Configuración")
    proveedor = st.selectbox("Proveedor", list(PROVEEDORES))
    modelo = st.selectbox("Modelo", PROVEEDORES[proveedor]["modelos"])
    api_key = st.text_input(f"API key de {proveedor}", type="password")
    temperatura = st.slider("Temperatura", 0.0, 1.0, TEMPERATURE, 0.1,
                            help="Los modelos gpt-5.4 no admiten temperatura y la ignoran.")
    fase_visible = "Definición del producto" if st.session_state.fase == "producto" else "Preferencias técnicas"
    st.markdown(f"**Fase actual:** {fase_visible}")
    st.caption("La API key solo se usa durante esta sesión: no se guarda en ningún sitio.")

# Modelo creado una vez leída la configuración. Sin clave no hay modelo y el
# chat y los botones quedan desactivados.
llm = None
if api_key.strip():
    llm = crear_llm(proveedor, modelo, api_key.strip(), temperatura)

columna_chat, columna_documentos = st.columns([5, 4], gap="large")

# ---------------------------------------------------------------------------
# Chat: un único hilo por sesión.
# ---------------------------------------------------------------------------
with columna_chat:
    mostrar_avisos()
    if llm is None:
        st.info(f"Introduce tu API key de {proveedor} en la barra lateral para empezar.")

    caja_mensajes = st.container(height=560)
    with caja_mensajes:
        for mensaje in st.session_state.mensajes:
            with st.chat_message(mensaje["rol"], avatar=AVATARES[mensaje["rol"]]):
                st.markdown(mensaje["contenido"])

    texto = st.chat_input("Escribe tu mensaje…", disabled=llm is None)
    if texto:
        # El historial se convierte ANTES de añadir el mensaje nuevo: la cadena
        # recibe por separado el historial y el mensaje actual.
        historial = a_mensajes_langchain(st.session_state.mensajes)
        with caja_mensajes:
            with st.chat_message("user", avatar=AVATARES["user"]):
                st.markdown(texto)
            with st.chat_message("assistant", avatar=AVATARES["assistant"]), st.spinner("Pensando…"):
                try:
                    respuesta = responder_conversacion(
                        texto, historial, st.session_state.fase, llm,
                        st.session_state.prd_markdown)
                except Exception as error:
                    respuesta = None
                    st.session_state.error = (
                        f"El modelo no ha respondido ({resumir_error(error)}). "
                        "Tu mensaje no se ha guardado: vuelve a enviarlo.")
        if respuesta is not None:
            if st.session_state.fase == "tecnica":
                # Se guarda la pregunta junto con la respuesta: una respuesta como «A»
                # no se entiende sin las opciones que la acompañaban.
                pregunta = st.session_state.mensajes[-1]["contenido"]
                st.session_state.preferencias_tecnicas.append(
                    f"Pregunta: {pregunta}\nRespuesta: {texto}")
            # Información nueva después de generar el documento técnico: puede haber cambiado.
            if st.session_state.documento_tecnico is not None:
                st.session_state.documento_tecnico_pendiente = True
            agregar_mensaje("user", texto)
            agregar_mensaje("assistant", respuesta)
        st.rerun()

# ---------------------------------------------------------------------------
# Acciones y documentos generados.
# ---------------------------------------------------------------------------
with columna_documentos:
    st.subheader("Documentos")
    hay_conversacion = any(m["rol"] == "user" for m in st.session_state.mensajes)
    # El botón del siguiente paso se resalta con type="primary".
    completados = pasos_completados()
    boton_prd, boton_tecnico = st.columns([2, 3])
    with boton_prd:
        etiqueta = "Actualizar PRD" if st.session_state.prd else "Generar PRD"
        if st.button(etiqueta, key="boton_prd", width="stretch", icon=":material/description:",
                     type="primary" if completados == 0 else "secondary",
                     disabled=llm is None or not hay_conversacion):
            with st.spinner("Generando el PRD…"):
                accion_generar_prd(llm)
            st.rerun()
    with boton_tecnico:
        etiqueta = ("Actualizar documento técnico" if st.session_state.documento_tecnico
                    else "Generar documento técnico")
        if st.button(etiqueta, key="boton_tecnico", width="stretch", icon=":material/build:",
                     type="primary" if completados in (2, 3) else "secondary",
                     disabled=llm is None or st.session_state.prd is None):
            with st.spinner("Consultando el corpus y generando el documento técnico…"):
                accion_generar_documento_tecnico(llm, proveedor, api_key.strip())
            st.rerun()

    pestana_prd, pestana_tecnico, pestana_fuentes = st.tabs(
        ["PRD", "Documento técnico", "Fuentes (RAG)"])
    with pestana_prd:
        mostrar_documento(st.session_state.prd_markdown, st.session_state.version_prd,
                          "PRD.md", "prd",
                          "Todavía no hay PRD. Describe tu idea en el chat y pulsa «Generar PRD».")
    with pestana_tecnico:
        if st.session_state.documento_tecnico_pendiente:
            st.warning("Hay información nueva desde que se generó este documento: "
                       "pulsa «Actualizar documento técnico».", icon=":material/update:")
        mostrar_documento(st.session_state.documento_tecnico_markdown,
                          st.session_state.version_documento_tecnico, "docu_tech.md", "tecnico",
                          "Todavía no hay documento técnico. Se genera después del PRD.")
    with pestana_fuentes:
        mostrar_fuentes()
