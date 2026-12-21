// Brújula de la cabecera: la aguja apunta al paso actual de la ruta y, al pasar
// el ratón por otro paso, gira hacia él. Es solo decoración: no lee ni cambia
// nada de la aplicación. app.py lo carga junto a la cabecera con st.html.
(() => {
  // Streamlit puede tener un instante dos cabeceras al volver a pintar: se usa la última.
  const cabeceras = document.querySelectorAll("header.cabecera");
  const cabecera = cabeceras[cabeceras.length - 1];
  if (!cabecera) return;
  const brujula = cabecera.querySelector(".brujula");
  const aguja = cabecera.querySelector(".aguja");
  const ruta = cabecera.querySelector(".ruta");
  const pasos = [...cabecera.querySelectorAll(".paso")];
  const actual = cabecera.querySelector(".paso.actual") || pasos[pasos.length - 1];
  const sinMovimiento = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Rumbo en grados (0 = norte, sentido horario) desde el centro de la brújula
  // hasta la marca de un paso.
  function rumboHacia(paso) {
    const centro = brujula.getBoundingClientRect();
    const marca = paso.querySelector(".marca").getBoundingClientRect();
    const dx = marca.left + marca.width / 2 - (centro.left + centro.width / 2);
    const dy = marca.top + marca.height / 2 - (centro.top + centro.height / 2);
    return Math.atan2(dx, -dy) * 180 / Math.PI;
  }

  // Ángulo que tiene la aguja en este momento, aunque esté a mitad de un giro.
  function rumboVisible() {
    const matriz = new DOMMatrixReadOnly(getComputedStyle(aguja).transform);
    return Math.atan2(matriz.b, matriz.a) * 180 / Math.PI;
  }

  // Gira la aguja con una pequeña oscilación al final, como una brújula de verdad.
  function girar(destino, animar = true) {
    // Streamlit vuelve a crear la cabecera en cada cambio de paso. La primera vez
    // que gira esta aguja, sale del último rumbo guardado en window (o del este,
    // donde la pinta el CSS); después, del ángulo que se ve en ese momento.
    const origen = aguja.dataset.girada ? rumboVisible() : (window.speclabRumbo ?? 90);
    aguja.dataset.girada = "sí";
    aguja.getAnimations().forEach((animacion) => animacion.cancel());
    window.speclabRumbo = destino;
    aguja.style.transform = `rotate(${destino}deg)`;
    const giro = destino - origen;
    if (sinMovimiento || !animar || Math.abs(giro) < 1) return;
    const vaiven = Math.sign(giro) * Math.min(14, Math.abs(giro) / 3 + 4);
    aguja.animate([
      { transform: `rotate(${origen}deg)` },
      { transform: `rotate(${destino + vaiven}deg)`, offset: 0.5 },
      { transform: `rotate(${destino - vaiven / 2}deg)`, offset: 0.72 },
      { transform: `rotate(${destino + vaiven / 5}deg)`, offset: 0.88 },
      { transform: `rotate(${destino}deg)` },
    ], { duration: 1300, easing: "ease-out" });
  }

  // Se espera un fotograma para que la cabecera ya tenga su tamaño definitivo.
  requestAnimationFrame(() => girar(rumboHacia(actual)));
  pasos.forEach((paso) => paso.addEventListener("mouseenter", () => girar(rumboHacia(paso))));
  ruta.addEventListener("mouseleave", () => girar(rumboHacia(actual)));

  // Si la ruta cambia de tamaño (ventana más estrecha, barra lateral plegada…),
  // los pasos se recolocan: se reajusta la aguja sin animación. El observador
  // desaparece con la cabecera cuando Streamlit la vuelve a crear.
  new ResizeObserver(() => girar(rumboHacia(actual), false)).observe(ruta);
})();
