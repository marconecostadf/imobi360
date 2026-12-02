import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { AlertTriangle, CheckCircle2, Download, Trash2, Upload } from "lucide-react-native";
import { api, errMsg, openFile, shareFile, upload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLeaves } from "@/src/hooks";
import { brl, fmtDate, fmtDateTime, todayISO } from "@/src/format";
import { pickDocument } from "@/src/pick";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, DateInput, Empty, H, P, Screen, Select, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

function Preview({ t, onDone }: { t: any; onDone: () => void }) {
  const { user } = useAuth();
  const d = t.diff;
  const [all, setAll] = useState(false);
  const pub = async () => { try { await api.post(`/tabelas/${t.id}/publicar`); toast.success("Tabela publicada"); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  const desc = async () => { await api.del(`/tabelas/${t.id}`).catch((e) => toast.error(errMsg(e))); onDone(); };
  return (
    <Card style={{ borderColor: C.accent }} testID="tabela-preview">
      <H>Pré-visualização — versão {t.versao}</H>
      <View style={st.stats}>
        {[["Lotes na tabela", d.resumo.total], ["Mudaram de valor", d.resumo.mudou], ["Entraram", d.resumo.novos], ["Voltaram", d.resumo.voltou], ["Saíram", d.resumo.saiu]].map(([k, v]) => (
          <View key={k} style={st.stat}><Text style={st.k}>{k}</Text><Text style={st.v} testID={`diff-${k}`}>{v}</Text></View>
        ))}
      </View>
      {d.alertas.length > 0 && <Banner tone="error" testID="diff-alertas">{d.alertas.map((a: string) => <View key={a} style={s.row}><AlertTriangle size={14} color={C.error} /><Text style={[s.p, s.flex, { color: C.error }]}>{a}</Text></View>)}</Banner>}
      {t.leitura?.pendentes?.length > 0 && (
        <Banner testID="leitura-pendentes">
          <Text style={[s.p, s.bold]}>Linhas do PDF não importadas ({t.leitura.pendentes.length}) — normalmente linhas ocultas na planilha; confira no arquivo</Text>
          {t.leitura.pendentes.map((x: any, i: number) => <Text key={i} style={s.p} testID={`leitura-pendente-${i}`}>Pág. {x.pagina} · {x.quadra ? `Quadra ${x.quadra}` : "quadra não identificada"} · lote {x.lote} ({String(x.area).replace(".", ",")} m²): {x.motivo}</Text>)}
        </Banner>
      )}
      {d.divergencias.length > 0 && <Banner testID="diff-divergencias"><Text style={[s.p, s.bold]}>Divergências entre planos impressos e recalculados ({d.divergencias.length})</Text>{d.divergencias.slice(0, 30).map((x: any, i: number) => <Text key={i} style={st.small}>{x.lote.replace("|", " / ")} · {x.plano}: tabela {brl(x.tabela)} × calculado {brl(x.calculado)}</Text>)}</Banner>}
      {d.mudou.slice(0, 60).map((m: any) => <View key={m.lote} style={st.row}><Text style={[s.p, s.flex]}>{m.lote.replace("|", " / ")}</Text><Text style={st.small}>{brl(m.de)} → <Text style={s.bold}>{brl(m.para)}</Text> · {m.status}</Text></View>)}
      <Btn small variant="ghost" label={all ? "Ocultar lotes extraídos" : `Ver lotes extraídos (${t.items.length})`} onPress={() => setAll(!all)} testID="tabela-ver-lotes" />
      {all && t.items.map((i: any) => <Text key={i.quadra + i.lote} style={st.small}>{i.quadra} / {i.lote} · {i.area} m² · {brl(i.valor_tabela)} · desc. {brl(i.desconto_tabela)} · <Text style={s.bold}>{brl(i.valor_final)}</Text></Text>)}
      <View style={s.row}>
        <Btn style={s.flex} variant="outline" label="Descartar" onPress={desc} testID="tabela-descartar-btn" />
        <Btn style={s.flex} label="Confirmar e publicar" onPress={pub} disabled={user?.role !== "ADMIN"} testID="tabela-publicar-btn" />
      </View>
    </Card>
  );
}

const STATUS_LABEL: Record<string, string> = { rascunho: "rascunho", substituida: "substituída" };

export default function Tabelas() {
  const { user } = useAuth();
  const podeExcluir = user?.role === "GERENTE_ADM";
  const { options, label, leaves } = useLeaves();
  const [lid, setLid] = useState("");
  const [metodo, setMetodo] = useState("planilha");
  const [vig, setVig] = useState(todayISO());
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<any>(null);
  const [hist, setHist] = useState<any[] | null>(null);
  const loadHist = () => api.get("/tabelas", { loteamento_id: lid || undefined }).then(setHist).catch(() => setHist([]));
  useEffect(() => { loadHist(); }, [lid]); // eslint-disable-line
  const send = async () => {
    if (!lid) return toast.error("Selecione o loteamento/subdivisão");
    const f = await pickDocument(metodo === "ia" ? ["application/pdf", "image/*"] : ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "text/csv", "text/comma-separated-values", "*/*"]);
    if (!f) return;
    setBusy(true);
    try { setDraft(await upload("/tabelas/importar", f, { loteamento_id: lid, metodo, vigencia: vig })); loadHist(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const nome = (id: string) => { const l = leaves.find((x) => x.id === id); return l ? label(l) : "-"; };
  const excluir = async (t: any) => {
    const arqs = (t.arquivos || [{ nome: t.arquivo_nome }]).map((a: any) => a.nome).filter(Boolean).join(", ");
    if (!(await confirm("Excluir importação", `Excluir a importação v${t.versao} de ${nome(t.loteamento_id)}${arqs ? ` (${arqs})` : ""}? A versão sai do histórico e os arquivos enviados são apagados. Não dá para desfazer.`))) return;
    try {
      await api.del(`/tabelas/${t.id}/importacao`);
      toast.success("Importação excluída");
      if (draft?.id === t.id) setDraft(null);
      loadHist();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Screen back title="Tabelas de preços" sub="Importe o PDF da loteadora (IA) ou a planilha modelo. Nada é publicado sem sua confirmação." onRefresh={loadHist} testID="tabelas-page">
      <Btn variant="outline" label="Planilha modelo" icon={<Download size={16} color={C.onSurface} />} onPress={() => shareFile("/tabelas/modelo", "modelo_tabela_precos.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet").catch((e) => toast.error(errMsg(e)))} testID="tabela-modelo-btn" />
      <Card>
        <Select label="Loteamento / subdivisão" value={lid} onChange={setLid} options={options} testID="tabela-loteamento-select" />
        <Select label="Método" value={metodo} onChange={setMetodo} allowEmpty={false} options={[{ value: "planilha", label: "Planilha (XLSX/CSV)" }, { value: "ia", label: "PDF/Imagem com IA (Claude)" }]} testID="tabela-metodo-select" />
        <DateInput label="Início da vigência" value={vig} onChange={setVig} testID="tabela-vigencia-input" />
        <Btn label={busy ? (metodo === "ia" ? "IA lendo a tabela…" : "Importando…") : "Enviar arquivo"} loading={busy} icon={<Upload size={16} color={C.onBrandPrimary} />} onPress={send} testID="tabela-upload-btn" />
      </Card>
      {draft && draft.status === "rascunho" && <Preview t={draft} onDone={() => { setDraft(null); loadHist(); }} />}
      <H>Histórico de versões</H>
      {!hist ? null : hist.length === 0 ? <Empty>Nenhuma tabela importada.</Empty> : hist.map((t) => (
        <View key={t.id} style={st.hist} testID={`tabela-row-${t.versao}`}>
          <View style={s.row}><Text style={[s.p, s.bold, s.flex]}>{nome(t.loteamento_id)} · v{t.versao}</Text>{t.status === "publicada" ? <View style={s.row}><CheckCircle2 size={14} color={C.success} /><Text style={[st.small, { color: C.success }]}>vigente</Text></View> : <Text style={st.small}>{STATUS_LABEL[t.status] || t.status}</Text>}</View>
          <Text style={st.small}>Vigência {fmtDate(t.vigencia_inicio)}{t.vigencia_fim ? ` → ${fmtDate(t.vigencia_fim)}` : ""} · {t.metodo} · {t.created_by_name} · {fmtDateTime(t.created_at)}</Text>
          <View style={[s.row, { flexWrap: "wrap" }]}>
            {t.arquivo_id && <Btn small variant="ghost" style={{ maxWidth: "100%" }} label={t.arquivo_nome || "Arquivo"} onPress={() => openFile(`/files/${t.arquivo_id}`)} testID={`tabela-arquivo-${t.versao}`} />}
            {t.status === "rascunho" && <Btn small variant="outline" label="Revisar" onPress={async () => setDraft(await api.get(`/tabelas/${t.id}`))} testID={`tabela-revisar-${t.versao}`} />}
            {podeExcluir && t.status !== "publicada" && <Btn small variant="ghost" label="Excluir" icon={<Trash2 size={14} color={C.error} />} onPress={() => excluir(t)} testID={`tabela-excluir-${t.versao}`} />}
          </View>
        </View>
      ))}
      <P muted>A publicação é feita somente pelo administrador.{podeExcluir ? " Como Gerente Administrativo, você pode excluir importações que não vão ser usadas (rascunhos e versões substituídas); a tabela vigente não pode ser excluída." : ""}</P>
    </Screen>
  );
}

const st = StyleSheet.create({
  stats: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  stat: { flexBasis: "30%", flexGrow: 1, backgroundColor: C.surfaceTertiary, borderRadius: 12, padding: 10 },
  k: { fontFamily: F.bodyBold, fontSize: 9.5, textTransform: "uppercase", color: C.muted },
  v: { fontFamily: F.display, fontSize: 22, color: C.onSurface },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  row: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6, gap: 2 },
  hist: { backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 12, gap: 4 },
});
