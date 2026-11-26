import { useEffect, useState } from "react";
import { Modal, Pressable, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { C } from "@/src/theme";
import { Btn, H, P } from "@/src/ui";
import { toast } from "@/src/toast";

// Ordem PESSOAL das colunas do kanban (salva no usuário); [] = ordem padrão
export function useOrdemPessoal(): [string[], (o: string[]) => void] {
  const [ordem, setOrdem] = useState<string[]>([]);
  useEffect(() => { api.get("/crm/minha-ordem").then((r: any) => setOrdem(r.ordem || [])).catch(() => {}); }, []);
  const salvar = async (o: string[]) => { setOrdem(o); try { await api.put("/crm/minha-ordem", { ordem: o }); } catch (e) { toast.error(errMsg(e)); } };
  return [ordem, salvar];
}

export const ordenar = (colunas: any[], ordem: string[]) => {
  const pos = new Map(ordem.map((id, i) => [id, i]));
  return colunas.map((c, i) => [c, pos.has(c.id) ? pos.get(c.id) as number : ordem.length + i] as [any, number]).sort((a, b) => a[1] - b[1]).map((x) => x[0]);
};

export const mover = (cols: any[], id: string, para: number) => {
  const ids = cols.map((c) => c.id).filter((x) => x !== id);
  ids.splice(Math.max(0, Math.min(para, ids.length)), 0, id);
  return ids;
};

const Mini = ({ label, onPress, disabled, testID, cor }: any) => (
  <Pressable onPress={onPress} disabled={disabled} testID={testID} style={{ opacity: disabled ? 0.35 : 1, borderWidth: 1, borderColor: cor || C.border, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3 }}>
    <Text style={{ fontSize: 11, color: cor || C.onSurface }}>{label}</Text></Pressable>);

// No celular: "Mover para a esquerda/direita" e APAGAR COLUNA (Gerente Adm./Diretor/Admin)
export function MenuColuna({ col, idx, total, onMover, podeApagar, onApagar }: any) {
  return (
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
      <Mini label="◀ Mover" disabled={idx === 0} onPress={() => onMover(idx - 1)} testID={`crm-coluna-esq-${col.id}`} />
      <Mini label="Mover ▶" disabled={idx === total - 1} onPress={() => onMover(idx + 1)} testID={`crm-coluna-dir-${col.id}`} />
      {podeApagar && <Mini label="Apagar coluna" cor={C.error} onPress={onApagar} testID={`crm-coluna-apagar-${col.id}`} />}
    </View>);
}

export function ApagarColuna({ cid, onClose, onDone }: { cid: string; onClose: () => void; onDone: () => void }) {
  const [p, setP] = useState<any>(null);
  const [dest, setDest] = useState("");
  const [conf, setConf] = useState<string | null>(null);
  useEffect(() => { api.get(`/crm/colunas/${cid}/apagar`).then(setP).catch((e: any) => { toast.error(errMsg(e)); onClose(); }); }, [cid]); // eslint-disable-line
  const ir = async () => {
    try {
      const d: any = await api.post(`/crm/colunas/${cid}/apagar`, { destino: dest, confirmar: !!conf });
      toast.success(`Coluna ${p.nome} apagada${d.movidos ? ` – ${d.movidos} lead(s) movidos para ${d.destino}` : ""}`);
      onDone();
    } catch (e: any) { if (e?.detail?.code === "confirmar_apagar") setConf(e.detail.message); else toast.error(errMsg(e)); }
  };
  if (!p) return null;
  return (
    <Modal visible transparent animationType="slide" onRequestClose={onClose}>
      <View style={{ flex: 1, justifyContent: "flex-end", backgroundColor: "rgba(0,0,0,0.4)" }}>
        <View style={{ backgroundColor: C.surface, padding: 16, gap: 10, borderTopLeftRadius: 16, borderTopRightRadius: 16 }} testID="apagar-coluna-dialog">
          <H>Apagar coluna {p.nome}</H>
          {p.motivo_protegida ? <P style={{ color: C.error }} testID="apagar-coluna-protegida">{p.motivo_protegida}</P> : <>
            <P testID="apagar-coluna-qtd">{p.leads ? `Esta coluna tem ${p.leads} lead(s) (de todos os corretores). Escolha para onde eles vão:` : "Esta coluna não tem leads."}</P>
            {p.leads > 0 && <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>{p.destinos.map((x: any) => <Mini key={x.id} label={x.nome} cor={dest === x.id ? C.accent : undefined} onPress={() => { setDest(x.id); setConf(null); }} testID={`apagar-coluna-destino-${x.id}`} />)}</View>}
            {!!conf && <P testID="apagar-coluna-confirmacao">{conf}</P>}
            <Btn label={conf ? "Confirmar e apagar" : "Apagar coluna"} variant="danger" disabled={p.leads > 0 && !dest} onPress={ir} testID="apagar-coluna-ok" />
          </>}
          <Btn label="Cancelar" variant="ghost" onPress={onClose} testID="apagar-coluna-cancelar" />
        </View>
      </View>
    </Modal>);
}
