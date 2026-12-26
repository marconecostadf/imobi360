/** Teclado do celular: ele cobre a página sem mudar a altura dela, e as janelas (Dialog) ficavam por baixo.
 *  Mede a área realmente visível e publica em <html> (data-teclado, --vis-altura, --vis-topo); o index.css reposiciona as janelas. */
const MINIMO = 120; // px cobertos para considerar que é o teclado (e não a barra do navegador)
const digitavel = (el) => !!el && (el.tagName === "TEXTAREA" || el.isContentEditable || (el.tagName === "INPUT" && !["checkbox", "radio", "file", "button", "submit", "range", "color"].includes(el.type)));

export function vigiarTeclado() {
  const vv = window.visualViewport;
  if (!vv) return;
  const raiz = document.documentElement;
  const medir = () => {
    const el = document.activeElement;
    // altura × zoom: o iPhone aproxima a tela ao focar um campo, e isso não é teclado
    const aberto = digitavel(el) && raiz.clientHeight - vv.height * vv.scale > MINIMO;
    if (!aberto) { raiz.removeAttribute("data-teclado"); return; }
    raiz.style.setProperty("--vis-altura", `${vv.height}px`);
    raiz.style.setProperty("--vis-topo", `${vv.offsetTop}px`);
    if (!raiz.hasAttribute("data-teclado")) {
      raiz.setAttribute("data-teclado", "");
      requestAnimationFrame(() => el.closest("[data-janela]") && el.scrollIntoView({ block: "nearest" }));
    }
  };
  vv.addEventListener("resize", medir);
  vv.addEventListener("scroll", medir);
  document.addEventListener("focusout", () => setTimeout(medir, 100));
}
