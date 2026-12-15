import { useCallback, useEffect, useState } from "react";
import { Linking, Platform } from "react-native";
import * as Clipboard from "expo-clipboard";
import { api } from "@/src/api";
import { digits, waNum } from "@/src/format";
import { toast } from "@/src/toast";

/** Re-renderiza a cada `ms` (contagem regressiva "vence em …" ao vivo). */
export function useTick(ms = 30000) {
  const [, setT] = useState(0);
  useEffect(() => { const i = setInterval(() => setT((x) => x + 1), ms); return () => clearInterval(i); }, [ms]);
}


/** Loteamentos "folha" (sem subdivisões) — mesmo critério do web (useLeaves). */
export function useLeaves() {
  const [all, setAll] = useState<any[]>([]);
  const [loaded, setLoaded] = useState(false);
  useEffect(() => { api.get("/loteamentos").then((d) => setAll(d || [])).catch(() => {}).finally(() => setLoaded(true)); }, []);
  const leaves = all.filter((l) => !all.some((s) => s.parent_id === l.id));
  const label = (l: any) => { const p = all.find((x) => x.id === l.parent_id); return p ? `${p.nome} › ${l.nome}` : l.nome; };
  return { all, leaves, loaded, options: leaves.map((l) => ({ value: l.id, label: label(l) })), label };
}

/** Algum produto usa o espelho de vendas? Se nenhum usa, a aba Espelho e o atalho do Painel somem (mesmo critério do web). */
export function useEspelhoAtivo(ligado = true) {
  const [ativo, setAtivo] = useState(true);
  useEffect(() => { if (ligado) api.get("/espelho/ativo").then((d: any) => setAtivo(!!d?.ativo)).catch(() => {}); }, [ligado]);
  return ativo;
}

// "Novo cliente" aberto a partir de uma lista de seleção avisa quem estava esperando.
const criados = new Set<(id: string) => void>();
export const emitClienteCriado = (id: string) => criados.forEach((f) => f(id));
export function useClienteCriado(fn: (id: string) => void) {
  useEffect(() => { criados.add(fn); return () => { criados.delete(fn); }; }, [fn]);
}

/** Clientes ativos do cadastro único (backend: nome garantido, `rotulo`, ordem alfabética). Recarrega quando um cliente é criado. */
export function useClientes() {
  const [list, setList] = useState<any[]>([]);
  const load = useCallback(() => { api.get("/people", { tipo: "cliente" }).then(setList).catch(() => {}); }, []);
  useEffect(() => { load(); }, [load]);
  useClienteCriado(load);
  return list;
}

/** Carrega um recurso; devolve [data, reload, error]. */
export function useLoad<T = any>(fn: () => Promise<T>, deps: any[] = []): [T | null, () => Promise<void>, string] {
  const [d, setD] = useState<T | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(async () => {
    try { setD(await fn()); setErr(""); } catch (e: any) { setErr(e?.message || "Erro ao carregar"); }
  }, deps); // eslint-disable-line
  useEffect(() => { load(); }, [load]);
  return [d, load, err];
}

export function openWhatsApp(phone: string | undefined, text: string) {
  const ph = digits(phone);
  const url = `https://wa.me/${ph ? waNum(ph) : ""}?text=${encodeURIComponent(text)}`;
  if (Platform.OS === "web") window.open(url, "_blank");
  else Linking.openURL(url).catch(() => toast.error("Não foi possível abrir o WhatsApp"));
}

export async function copy(text: string, msg = "Copiado") {
  await Clipboard.setStringAsync(text);
  toast.success(msg);
}
