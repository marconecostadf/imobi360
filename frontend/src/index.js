import React from "react";
import ReactDOM from "react-dom/client";
import "@/index.css";
import App from "@/App";
import { instalarWhats } from "@/lib/whats";
import { vigiarTeclado } from "@/lib/teclado";
import { BUILD_ID, definirVersao } from "@/version";

instalarWhats();
vigiarTeclado();

// número desta versão = o atribuído ao build implantado (fonte única /api/version)
const ctl = new AbortController();
setTimeout(() => ctl.abort(), 2500);
fetch(`${process.env.REACT_APP_BACKEND_URL}/api/version?build=${BUILD_ID}`, { cache: "no-store", signal: ctl.signal }).then((r) => r.json()).then((d) => definirVersao(d.versao_do_build)).catch(() => {})
  .finally(() => ReactDOM.createRoot(document.getElementById("root")).render(<App />));

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register(`/sw.js?v=${BUILD_ID}`).catch(() => {}));
}
