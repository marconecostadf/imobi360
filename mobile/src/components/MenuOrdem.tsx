import { useEffect, useRef, useState } from "react";
import { PanResponder } from "react-native";
import { api, errMsg } from "@/src/api";
import { toast } from "@/src/toast";

// Itens salvos voltam às posições escolhidas; itens novos ficam na posição padrão
export const ordenarMenu = <T,>(lista: T[], ordem: string[] = [], key: (n: T) => string) => {
  const set = new Set(ordem);
  const sel = ordem.map((k) => lista.find((n) => key(n) === k)).filter(Boolean) as T[];
  let i = 0;
  return lista.map((n) => (set.has(key(n)) ? sel[i++] : n));
};

export const moverItem = <T,>(l0: T[], de: number, para: number) => { const l = [...l0]; const [x] = l.splice(de, 1); l.splice(para, 0, x); return l; };

// Ordem PESSOAL do menu, salva no usuário (chaves "app" e "app_grupos"; o web usa "web")
export function useOrdemMenu(uid?: string): [any, (chave: string, lista: string[] | null) => void] {
  const [p, setP] = useState<any>({});
  useEffect(() => { if (uid) api.get("/me/prefs/menu_ordem").then((r: any) => setP(r || {})).catch(() => {}); }, [uid]);
  const salvar = (chave: string, lista: string[] | null) => {
    const n = { ...p, [chave]: lista || [] };
    if (!lista) n.app_grupos = [];
    setP(n);
    api.put("/me/prefs/menu_ordem", n).then(() => toast.success(lista ? "Ordem do menu salva" : "Ordem padrão do menu restaurada")).catch((e) => toast.error(errMsg(e)));
  };
  return [p, salvar];
}

// Tocar e SEGURAR solta o item; arrastar mostra onde vai ficar; soltar salva
export function useArrasteRN(n: number, onSoltar: (de: number, para: number) => void, alturaFixa?: number) {
  const [arr, setArr] = useState<{ de: number; para: number } | null>(null);
  const a = useRef(arr); a.current = arr;
  const h = useRef(alturaFixa || 56);
  const nR = useRef(n); nR.current = n;
  const cb = useRef(onSoltar); cb.current = onSoltar;
  const pegou = useRef(false);
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponderCapture: () => !!a.current,
    onMoveShouldSetPanResponderCapture: () => !!a.current,
    onPanResponderGrant: () => { pegou.current = true; return true; },
    onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_, g) => {
      const x = a.current; if (!x) return;
      const p = Math.max(0, Math.min(nR.current - 1, x.de + Math.round(g.dy / h.current)));
      if (p !== x.para) { a.current = { ...x, para: p }; setArr(a.current); }
    },
    onPanResponderRelease: () => { const x = a.current; pegou.current = false; a.current = null; setArr(null); if (x && x.para !== x.de) cb.current(x.de, x.para); },
    onPanResponderTerminate: () => { pegou.current = false; a.current = null; setArr(null); },
  })).current;
  const iniciar = (i: number) => { a.current = { de: i, para: i }; setArr(a.current); };
  const soltouSemArrastar = () => setTimeout(() => { if (!pegou.current && a.current) { a.current = null; setArr(null); } }, 50);
  const medir = (e: any) => { if (!alturaFixa) h.current = e.nativeEvent.layout.height || 56; };
  return { arr, pan: pan.panHandlers, iniciar, soltouSemArrastar, medir };
}
