import { useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg, shareFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Card, Chip, DateInput, H, P, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { ExcluirEscala, Lixeira, podeExcluir } from "@/src/components/escala/Excluir";
import { erroEscala } from "@/src/components/escala/ErroEscala";

// Lista "Escalas salvas" (seção abaixo da montagem no celular) — espelha frontend/src/components/escala/Salvas.jsx
const br = (d?: string) => (d ? d.split("-").reverse().join("/") : "");
const COR: Record<string, string> = { RASCUNHO: C.muted, PUBLICADA: C.success, "PUBLICADA – ALTERAÇÕES PENDENTES": C.warning };

export async function publicarEscala(id: string, onOk?: () => void) {
  const go = async (confirmar: boolean): Promise<void> => {
    try { await api.post(`/escalas/${id}/publicar${confirmar ? "?confirmar=true" : ""}`, {}); toast.success("Escala publicada — corretores avisados"); onOk?.(); }
    catch (e: any) {
      const d = e?.detail || e?.data?.detail;
      if (d?.code === "confirmar_publicacao") { if (await confirm("Publicar mesmo assim?", `Alertas:\n• ${d.alertas.join("\n• ")}`)) return go(true); return; }
      if (d?.code === "publicacao_bloqueada") { await confirm("Publicação bloqueada", `Resolva antes:\n• ${d.bloqueios.join("\n• ")}`); return; }
      erroEscala(e);
    }
  };
  return go(false);
}

export function Salvas({ lista, locais, atual, onAbrir, onReload }: { lista: any[]; locais: any[]; atual?: string; onAbrir: (e: any) => void; onReload: () => void }) {
  const { can, user } = useAuth();
  const [exc, setExc] = useState<string | null>(null);
  const [lix, setLix] = useState(false);
  const [fl, setFl] = useState("");
  const [fs, setFs] = useState("");
  const [dup, setDup] = useState<any>(null);
  const [per, setPer] = useState({ inicio: "", fim: "" });
  const l = lista.filter((e) => (!fl || e.local_ids.includes(fl)) && (!fs || e.situacao.startsWith(fs)));
  const duplicar = async () => { try { const n = await api.post(`/escalas/${dup.id}/duplicar`, per); toast.success(`Rascunho criado: ${n.nome}`); setDup(null); onReload(); onAbrir(n); } catch (x) { toast.error(errMsg(x)); } };
  return (
    <Card testID="escalas-salvas">
      <H>Escalas salvas</H>
      {(can("escala.restaurar") || can("escala.excluir_total")) && <Btn small variant="ghost" label="Lixeira de escalas" onPress={() => setLix(true)} testID="salvas-lixeira" />}
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Chip label="Todos os locais" active={!fl} onPress={() => setFl("")} testID="salvas-f-local-todos" />
        {locais.map((x) => <Chip key={x.id} label={x.nome} active={fl === x.id} onPress={() => setFl(x.id)} testID={`salvas-f-local-${x.id}`} />)}
      </View>
      <View style={[s.row, { flexWrap: "wrap" }]}>{[["", "Todas"], ["RASCUNHO", "Rascunho"], ["PUBLICADA", "Publicada"], ["PUBLICADA –", "Alterações pendentes"]].map(([k, t]) => <Chip key={k} label={t} active={fs === k} onPress={() => setFs(k)} testID={`salvas-f-sit-${k || "todas"}`} />)}</View>
      {l.map((e) => (
        <View key={e.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8, gap: 3, backgroundColor: atual === e.id ? "#F0FDF4" : undefined }} testID={`salva-${e.id}`}>
          <Text style={[s.p, s.bold]}>{e.nome}</Text>
          <Text style={[s.p, { color: COR[e.situacao], fontWeight: "700" }]} testID={`salva-sit-${e.id}`}>{e.situacao} · {br(e.inicio)} a {br(e.fim)}</Text>
          <P muted>{e.locais_nomes.join(" + ")} · montada por {e.created_by || "—"} · {e.vagas_abertas} vaga(s) em aberto · {e.alertas} alerta(s)</P>
          <View style={[s.row, { flexWrap: "wrap" }]}>
            <Btn small label="Abrir / editar" onPress={() => onAbrir(e)} testID={`salva-abrir-${e.id}`} />
            <Btn small variant="outline" label="Duplicar" onPress={() => { setPer({ inicio: "", fim: "" }); setDup(e); }} testID={`salva-duplicar-${e.id}`} />
            {e.status === "rascunho" && can("escala.gerenciar") && <Btn small variant="outline" label="Publicar" onPress={() => publicarEscala(e.id, onReload)} testID={`salva-publicar-${e.id}`} />}
            {podeExcluir(can, user, e) && <Btn small variant="ghost" label="EXCLUIR ESCALA" onPress={() => setExc(e.id)} testID={`salva-excluir-${e.id}`} />}
            <Btn small variant="ghost" label="PDF" onPress={() => shareFile(`/escala/geral.pdf?inicio=${e.inicio}&fim=${e.fim}&escala_id=${e.id}`, `${e.nome}.pdf`).catch((x) => toast.error(errMsg(x)))} testID={`salva-imprimir-${e.id}`} />
          </View>
        </View>
      ))}
      {!l.length && <P muted testID="salvas-vazia">Nenhuma escala salva.</P>}
      {exc && <ExcluirEscala id={exc} onClose={() => setExc(null)} onDone={onReload} />}
      {lix && <Lixeira onClose={() => setLix(false)} onRestaurada={onReload} />}
      <Sheet visible={!!dup} onClose={() => setDup(null)} title={`Duplicar "${dup?.nome || ""}" para outro período`} testID="salva-duplicar-sheet">
        <DateInput label="Data inicial" value={per.inicio} onChange={(v) => setPer({ ...per, inicio: v })} testID="duplicar-inicio" />
        <DateInput label="Data final" value={per.fim} onChange={(v) => setPer({ ...per, fim: v })} testID="duplicar-fim" />
        <Btn label="Criar rascunho" onPress={duplicar} disabled={!per.inicio || !per.fim} testID="duplicar-confirmar" />
      </Sheet>
    </Card>
  );
}
