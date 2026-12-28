import { useEffect, useState } from "react";
import { Pressable, ScrollView, Text, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { api } from "@/src/api";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { abrirWhats } from "@/src/whats";
import { avisarContato } from "@/src/contatoLead";

export const statusCard = (ld: any) => [ld.status === "agendado" && "Agendado", /proposta/.test(ld.status || "") && "Proposta emitida", ld.orc_n > 0 && "Simulação feita",
  ld.followup_cor === "vermelho" && "Follow-up vencido"].filter(Boolean).join(" · ");

export const whatsDoLead = (ld: any, onDone?: () => void) => { const d = String(ld.telefone || "").replace(/\D/g, ""); if (d) { avisarContato(ld.id, "whatsapp", onDone); abrirWhats(`https://wa.me/${d}`); } };

// Botão duplo ▦ | ☰ (no celular só ícones; nome ao tocar e segurar), salvo por usuário neste aparelho
export function useModoCard(uid?: string): [string, (v: string) => void] {
  const k = `kanban_modo_${uid}`;
  const [m, setM] = useState("normal");
  useEffect(() => { AsyncStorage.getItem(k).then((v) => v && setM(v)); }, [k]);
  return [m, (v: string) => { setM(v); AsyncStorage.setItem(k, v); }];
}

export function ModoCard({ modo, setModo }: { modo: string; setModo: (v: string) => void }) {
  const b = (v: string, ico: string, nome: string) => (
    <Pressable onPress={() => setModo(v)} onLongPress={() => toast.info(nome)} testID={`crm-modo-${v}`} accessibilityLabel={nome}
      style={{ paddingHorizontal: 12, paddingVertical: 6, backgroundColor: modo === v ? C.accent : "transparent" }}>
      <Text style={{ fontWeight: "700", color: modo === v ? "#fff" : C.onSurface }}>{ico}</Text></Pressable>);
  return <View style={{ flexDirection: "row", borderWidth: 1, borderColor: C.border, borderRadius: 999, overflow: "hidden" }} testID="crm-modo">{b("normal", "▦", "NORMAL")}{b("reduzido", "☰", "REDUZIDO")}</View>;
}

export function useFiltroProduto(uid?: string) {
  const k = `kanban_produtos_${uid}`;
  const [sel, setSel] = useState<string[]>([]);
  const [prods, setProds] = useState<any[]>([]);
  useEffect(() => { AsyncStorage.getItem(k).then((v) => { try { if (v) setSel(JSON.parse(v)); } catch { /* valor inválido: Todos */ } }); api.get("/produtos").then((r: any) => setProds(r || [])).catch(() => {}); }, [k]);
  const salvar = (v: string[]) => { setSel(v); AsyncStorage.setItem(k, JSON.stringify(v)); };
  return { sel, salvar, prods };
}

export const passaProduto = (f: any, l: any) => { const ef = f.sel.filter((x: string) => f.prods.some((p: any) => p.id === x)); return !ef.length || ef.includes(l.produto?.id); };

// Filtro por PRODUTO (linha rola na horizontal); [] = Todos
export function FiltroProduto({ f, leads, user }: { f: any; leads: any[]; user: any }) {
  const cont: Record<string, number> = {};
  leads.forEach((l) => { const id = l.produto?.id; if (id) cont[id] = (cont[id] || 0) + 1; });
  const focado = user?.role === "CORRETOR" && user?.produto?.modo === "focado" ? new Set(user.produto.itens || []) : null;
  const lista = f.prods.filter((p: any) => !focado || focado.has(p.id) || cont[p.id]);
  const sel = f.sel.filter((x: string) => lista.some((p: any) => p.id === x));
  const todos = !sel.length;
  const clicar = (id: string) => { const nv = todos ? [id] : sel.includes(id) ? sel.filter((x: string) => x !== id) : [...sel, id]; f.salvar(nv.length === lista.length ? [] : nv); };
  const chip = (on: boolean, label: string, onPress: () => void, testID: string) => (
    <Pressable key={testID} onPress={onPress} testID={testID} style={{ borderWidth: 1, borderColor: on ? C.accent : C.border, backgroundColor: on ? C.accent : "transparent", borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5 }}>
      <Text style={{ fontSize: 12, fontWeight: "700", color: on ? "#fff" : C.onSurface }}>{label}</Text></Pressable>);
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }} testID="crm-filtro-produto">
      {chip(todos, `TODOS (${leads.length})`, () => f.salvar([]), "crm-produto-todos")}
      {lista.map((p: any) => chip(todos || sel.includes(p.id), `${p.nome} (${cont[p.id] || 0})`, () => clicar(p.id), `crm-produto-${p.id}`))}
    </ScrollView>);
}
