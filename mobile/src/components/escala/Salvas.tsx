import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg, shareFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Card, Chip, DateInput, H, Input, P, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { nomeDuplicada } from "@/src/escala";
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

// Vínculo entre escalas do mesmo produto: as vinculadas participam JUNTAS da roleta — espelha Vinculos de frontend/src/components/escala/Salvas.jsx
function Vinculos({ e, onClose, onMudou }: { e: any; onClose: () => void; onMudou: () => void }) {
  const { can } = useAuth();
  const [d, setD] = useState<any>(null);
  const pode = can("escala.gerenciar") || can("roleta.gerenciar");
  const load = () => api.get(`/escalas/${e.id}/vinculos`).then(setD).catch((x: any) => toast.error(errMsg(x)));
  useEffect(() => { load(); }, [e.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const vincular = async (o: any) => { try { await api.post(`/escalas/${e.id}/vinculos`, { outra_id: o.id }); toast.success("Escalas vinculadas — participam juntas da roleta"); load(); onMudou(); } catch (x) { toast.error(errMsg(x)); } };
  const desfazer = async (o: any) => { if (!(await confirm("Desfazer vínculo?", `Os plantões de "${o.nome}" deixam de entrar na roleta desta escala.`))) return; try { await api.delete(`/escalas/${e.id}/vinculos/${o.id}`); toast.success("Vínculo desfeito"); load(); onMudou(); } catch (x) { toast.error(errMsg(x)); } };
  const linha = (o: any) => `${o.nome} · ${o.locais_nomes.join(" + ") || "—"} · ${br(o.inicio)} a ${br(o.fim)}${o.status === "rascunho" ? " (rascunho)" : ""}`;
  return (
    <Sheet visible onClose={onClose} title={`Vincular escalas — ${e.nome}`} testID="escala-vinculos">
      {!d ? <P muted>Carregando…</P> : <>
        <P muted>Escalas vinculadas do mesmo produto{d.produtos.length ? ` (${d.produtos.join(", ")})` : ""} participam juntas da roleta. Só vale enquanto as duas estiverem publicadas.</P>
        <Text style={[s.p, s.bold]}>Vinculadas</Text>
        {d.vinculadas.map((o: any) => <View key={o.id} style={{ gap: 4 }} testID={`vinculo-${o.id}`}><P>{linha(o)}</P>{pode && <Btn small variant="ghost" label="Desfazer vínculo" onPress={() => desfazer(o)} testID={`vinculo-desfazer-${o.id}`} />}</View>)}
        {!d.vinculadas.length && <P muted testID="vinculos-vazio">Nenhuma escala vinculada.</P>}
        {pode && (d.sem_produto ? <P muted>Os locais desta escala não estão ligados a um produto — ligue o local ao produto no cadastro de locais para poder vincular.</P> : <>
          <Text style={[s.p, s.bold]}>Vincular a outra escala do mesmo produto</Text>
          {d.candidatas.map((o: any) => <View key={o.id} style={{ gap: 4 }}><P>{linha(o)}</P><Btn small variant="outline" label="Vincular" onPress={() => vincular(o)} testID={`vinculo-add-${o.id}`} /></View>)}
          {!d.candidatas.length && <P muted>Não há outra escala deste produto para vincular.</P>}
        </>)}
      </>}
    </Sheet>
  );
}

export function Salvas({ lista, locais, atual, onAbrir, onReload }: { lista: any[]; locais: any[]; atual?: string; onAbrir: (e: any) => void; onReload: () => void }) {
  const { can, user } = useAuth();
  const [exc, setExc] = useState<string | null>(null);
  const [lix, setLix] = useState(false);
  const [fl, setFl] = useState("");
  const [fs, setFs] = useState("");
  const [dup, setDup] = useState<any>(null);
  const [per, setPer] = useState({ inicio: "", fim: "" });
  const [nomeDup, setNomeDup] = useState<string | null>(null); // null = nome sugerido, que acompanha as datas até a pessoa editar
  const [dupBusy, setDupBusy] = useState(false);
  const nomeNovo = nomeDup ?? (dup ? nomeDuplicada(dup, per.inicio, per.fim) : "");
  const [vinc, setVinc] = useState<any>(null);
  const nomeDe: Record<string, string> = Object.fromEntries(lista.map((x) => [x.id, x.nome]));
  const l = lista.filter((e) => (!fl || e.local_ids.includes(fl)) && (!fs || e.situacao.startsWith(fs)));
  const duplicar = async () => { setDupBusy(true); try { const n = await api.post(`/escalas/${dup.id}/duplicar`, { ...per, nome: nomeNovo }); toast.success(`Rascunho criado: ${n.nome}`); setDup(null); onReload(); onAbrir(n); } catch (x) { erroEscala(x); } finally { setDupBusy(false); } };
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
          {(e.vinculadas || []).some((v: string) => nomeDe[v]) && <P testID={`salva-vinculadas-${e.id}`}>🔗 Vinculada a {(e.vinculadas || []).filter((v: string) => nomeDe[v]).map((v: string) => nomeDe[v]).join(", ")} — participam juntas da roleta</P>}
          <View style={[s.row, { flexWrap: "wrap" }]}>
            <Btn small label="Abrir / editar" onPress={() => onAbrir(e)} testID={`salva-abrir-${e.id}`} />
            <Btn small variant="outline" label="Duplicar" onPress={() => { setPer({ inicio: "", fim: "" }); setNomeDup(null); setDup(e); }} testID={`salva-duplicar-${e.id}`} />
            {e.status === "rascunho" && can("escala.gerenciar") && <Btn small variant="outline" label="Publicar" onPress={() => publicarEscala(e.id, onReload)} testID={`salva-publicar-${e.id}`} />}
            {podeExcluir(can, user, e) && <Btn small variant="ghost" label="EXCLUIR ESCALA" onPress={() => setExc(e.id)} testID={`salva-excluir-${e.id}`} />}
            <Btn small variant="ghost" label="Vincular escalas" onPress={() => setVinc(e)} testID={`salva-vincular-${e.id}`} />
            <Btn small variant="ghost" label="PDF" onPress={() => shareFile(`/escala/geral.pdf?inicio=${e.inicio}&fim=${e.fim}&escala_id=${e.id}`, `${e.nome}.pdf`).catch((x) => toast.error(errMsg(x)))} testID={`salva-imprimir-${e.id}`} />
          </View>
        </View>
      ))}
      {!l.length && <P muted testID="salvas-vazia">Nenhuma escala salva.</P>}
      {exc && <ExcluirEscala id={exc} onClose={() => setExc(null)} onDone={onReload} />}
      {lix && <Lixeira onClose={() => setLix(false)} onRestaurada={onReload} />}
      {vinc && <Vinculos e={vinc} onClose={() => setVinc(null)} onMudou={onReload} />}
      <Sheet visible={!!dup} onClose={() => setDup(null)} title="Duplicar escala" testID="salva-duplicar-sheet">
        <P muted>Cria um rascunho com os mesmos locais, participantes e regras de {dup?.nome} ({br(dup?.inicio)} a {br(dup?.fim)}).</P>
        <Input label="Nome da escala" value={nomeNovo} onChange={setNomeDup} testID="duplicar-nome" />
        <DateInput label="Data inicial" value={per.inicio} onChange={(v) => setPer({ ...per, inicio: v })} testID="duplicar-inicio" />
        <DateInput label="Data final" value={per.fim} min={per.inicio || undefined} onChange={(v) => setPer({ ...per, fim: v })} testID="duplicar-fim" />
        <Btn label="Criar rascunho" onPress={duplicar} loading={dupBusy} disabled={!per.inicio || !per.fim || per.fim < per.inicio} testID="duplicar-confirmar" />
      </Sheet>
    </Card>
  );
}
