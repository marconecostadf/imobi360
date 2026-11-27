import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";

export const chaveMenu = (n) => n.to;

// Itens salvos voltam às posições escolhidas; itens novos ficam na posição padrão
export const ordenarMenu = (lista, ordem = [], key = chaveMenu) => {
  const set = new Set(ordem);
  const sel = ordem.map((k) => lista.find((n) => key(n) === k)).filter(Boolean);
  let i = 0;
  return lista.map((n) => (set.has(key(n)) ? sel[i++] : n));
};

export const moverItem = (lista, de, para) => { const l = [...lista]; const [x] = l.splice(de, 1); l.splice(para, 0, x); return l; };

// Ordem PESSOAL do menu, salva no usuário (chave por plataforma: web / app)
export function useOrdemMenu(user, plat) {
  const [p, setP] = useState(() => user?.prefs?.menu_ordem || {});
  useEffect(() => { api.get("/me/prefs/menu_ordem").then((r) => setP(r.data || {})).catch(() => {}); }, [user?.id]);
  const salvar = (lista) => {
    const n = { ...p, [plat]: lista || [] };
    setP(n);
    api.put("/me/prefs/menu_ordem", n).then(() => toast.success(lista ? "Ordem do menu salva" : "Ordem padrão do menu restaurada", { id: "menu-ordem" })).catch((e) => toast.error(errMsg(e)));
  };
  return [p[plat] || [], salvar];
}

// Clicar (ou tocar) e SEGURAR solta o item; arrastar mostra onde vai ficar; soltar salva
export function useArrasteLista(onSoltar) {
  const [arr, setArr] = useState(null);
  const ref = useRef(null);
  const ini = useRef(null);
  const t = useRef(null);
  const ativo = useRef(false);
  const bloqClique = useRef(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const h = (e) => { if (ativo.current) e.preventDefault(); };
    el.addEventListener("touchmove", h, { passive: false });
    return () => el.removeEventListener("touchmove", h);
  }, []);
  const alvo = (y) => {
    const els = [...ref.current.querySelectorAll("[data-menu-idx]")];
    const k = els.findIndex((el) => { const r = el.getBoundingClientRect(); return y < r.top + r.height / 2; });
    return k < 0 ? els.length : k;
  };
  const fim = () => { clearTimeout(t.current); ini.current = null; ativo.current = false; setArr(null); };
  const down = (i) => (e) => {
    if (e.button > 0) return;
    const el = e.currentTarget;
    ini.current = { x: e.clientX, y: e.clientY, id: e.pointerId };
    clearTimeout(t.current);
    t.current = setTimeout(() => {
      ativo.current = true; bloqClique.current = true;
      try { el.setPointerCapture(ini.current.id); } catch (_) { /* sem captura */ }
      navigator.vibrate?.(30);
      setArr({ de: i, para: i });
    }, 350);
  };
  const cont = {
    ref,
    onPointerMove: (e) => {
      if (!ini.current) return;
      if (!ativo.current) { if (Math.hypot(e.clientX - ini.current.x, e.clientY - ini.current.y) > 8) { clearTimeout(t.current); ini.current = null; } return; }
      const p = alvo(e.clientY);
      setArr((a) => (a && a.para !== p ? { ...a, para: p } : a));
    },
    onPointerUp: () => { if (arr) { const para = arr.para > arr.de ? arr.para - 1 : arr.para; if (para !== arr.de) onSoltar(arr.de, para); } fim(); },
    onPointerCancel: fim,
    onClickCapture: (e) => { if (bloqClique.current) { e.preventDefault(); e.stopPropagation(); bloqClique.current = false; } },
  };
  const item = (i) => ({
    "data-menu-idx": i, onPointerDown: down(i), onContextMenu: (e) => e.preventDefault(), draggable: false,
    "data-arrastando": arr?.de === i ? "1" : undefined,
    style: { WebkitTouchCallout: "none", userSelect: "none", touchAction: arr ? "none" : undefined },
    extra: `${arr?.de === i ? " opacity-60 ring-2 ring-amber-400" : ""}${arr && arr.para === i && arr.de !== i && arr.de !== i - 1 ? " shadow-[0_-3px_0_0_#fbbf24]" : ""}`,
  });
  const fimLinha = (n) => !!arr && arr.para === n && arr.de !== n - 1;
  return { arr, cont, item, fimLinha };
}
