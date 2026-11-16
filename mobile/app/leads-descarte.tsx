import { useCallback, useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Card, Screen, Select, Sheet, confirm, s } from "@/src/ui";
import { ExcluirLeadBtn } from "@/src/components/ExcluirLead";
import { toast } from "@/src/toast";

/** Leads para descarte: somente GERENTE e GERENTE MASTER analisam (excluir, encerrar ou reativar e atribuir), inclusive em lote. */
export default function LeadsDescarte() {
  const [items, setItems] = useState<any[]>([]);
  const [sel, setSel] = useState<string[]>([]);
  const [re, setRe] = useState<any>(null);
  const [cors, setCors] = useState<any[]>([]);
  const load = useCallback(() => api.get("/crm/descartes").then((r: any) => { setItems(r); setSel([]); }).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); api.get("/users/options", { role: "CORRETOR" }).then(setCors).catch(() => {}); }, [load]);
  const decidir = async (ids: string[], acao: string, extra: any = {}): Promise<any> => {
    if (acao === "excluir" && !(await confirm("Excluir", `Excluir ${ids.length} lead(s) da base ativa? Fica só o registro mínimo da exclusão.`))) return;
    try {
      const r: any = await api.post("/crm/descartes/decidir", { lead_ids: ids, acao, ...extra });
      toast.success(`${r.feitos} lead(s) atualizado(s)`); setRe(null); load();
    } catch (e: any) {
      if (e?.status === 409 && e.detail?.code === "produto_nao_atendido" && (await confirm("Atribuir mesmo assim?", e.detail.message))) return decidir(ids, acao, { ...extra, confirmar_excecao: true });
      toast.error(errMsg(e));
    }
  };
  const tog = (id: string) => setSel(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  return (
    <Screen back title="Leads para descarte" sub="Excluir, encerrar (pode contatar) ou reativar e atribuir." onRefresh={load} testID="leads-descarte-page">
      {items.length > 0 && <View style={s.row}>
        <Btn style={s.flex} small variant="danger" label={`Excluir (${sel.length})`} disabled={!sel.length} onPress={() => decidir(sel, "excluir")} testID="descarte-lote-excluir" />
        <Btn style={s.flex} small variant="outline" label="Não excluir → Encerrar" disabled={!sel.length} onPress={() => decidir(sel, "encerrar")} testID="descarte-lote-encerrar" />
      </View>}
      {items.length > 0 && <ExcluirLeadBtn ids={sel} onDone={load} label="Excluir definitivamente (cascata)" testID="descarte-lote-excluir-cascata" />}
      {items.length === 0 ? <Text style={[s.p, s.muted]}>Nenhum lead aguardando análise de descarte.</Text> : items.map((ld) => (
        <Card key={ld.id} testID={`descarte-lead-${ld.id}`}>
          <Pressable onPress={() => tog(ld.id)} testID={`descarte-sel-${ld.id}`}>
            <Text style={[s.p, s.bold]}>{sel.includes(ld.id) ? "☑ " : "☐ "}{ld.nome} · {ld.produto?.nome}</Text>
            <Text style={[s.p, s.muted]}>Motivo: {ld.descarte?.motivo}{ld.descarte?.texto ? ` — ${ld.descarte.texto}` : ""} · pedido por {ld.descarte?.por_nome} em {fmtDateTime(ld.descarte?.em)}</Text>
          </Pressable>
          {(ld.historico || []).slice(-3).reverse().map((h: any, i: number) => <Text key={i} style={[s.p, { color: C.muted, fontSize: 12 }]}>{fmtDateTime(h.data)} {h.descricao}</Text>)}
          <View style={s.row}>
            <Btn style={s.flex} small variant="danger" label="Excluir" onPress={() => decidir([ld.id], "excluir")} testID={`descarte-excluir-${ld.id}`} />
            <Btn style={s.flex} small variant="outline" label="Encerrar" onPress={() => decidir([ld.id], "encerrar")} testID={`descarte-encerrar-${ld.id}`} />
            <Btn style={s.flex} small label="Reativar" onPress={() => setRe(ld)} testID={`descarte-reativar-${ld.id}`} />
          </View>
        </Card>
      ))}
      {!!re && <Sheet visible onClose={() => setRe(null)} title={`Reativar ${re.nome}`} testID="descarte-reativar-dialog">
        <Select label="Atribuir ao corretor" value={re._c || ""} onChange={(v) => setRe({ ...re, _c: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} testID="descarte-reativar-corretor" />
        <Btn label="Atribuir" disabled={!re._c} onPress={() => decidir([re.id], "reativar", { corretor_id: re._c })} testID="descarte-reativar-atribuir" />
        <Btn variant="outline" label="Enviar à roleta" onPress={() => decidir([re.id], "reativar", { roleta: true })} testID="descarte-reativar-roleta" />
      </Sheet>}
    </Screen>
  );
}
