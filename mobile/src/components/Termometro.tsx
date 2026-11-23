import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { FileSpreadsheet } from "lucide-react-native";
import { api, errMsg, uploadMany, openFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C, F } from "@/src/theme";
import { Btn, Chip, Input, P, Select, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

export const TERMO: any = {
  nao_avaliado: { rot: "Não avaliado", ic: "○", bg: "#F5F5F4", fg: "#57534E" },
  frio: { rot: "Frio", ic: "❄", bg: "#E0F2FE", fg: "#075985" },
  morno: { rot: "Morno", ic: "☀", bg: "#FEF3C7", fg: "#92400E" },
  quente: { rot: "Quente", ic: "🔥", bg: "#FEE2E2", fg: "#B91C1C" },
};
export const termoDe = (ld: any) => ld?.termometro?.valor || "nao_avaliado";
const vencido = (ld: any, dias = 3) => !ld?.encerrado && new Date(ld?.termometro?.em || ld?.created_at || 0).getTime() < Date.now() - dias * 864e5;

/** Selo do termômetro: toque para trocar (não muda a cor do card). */
export function TermoSelo({ ld, onChange, testID }: { ld: any; onChange?: () => void; testID: string }) {
  const [abrir, setAbrir] = useState(false);
  const [obs, setObs] = useState("");
  const v = termoDe(ld), T = TERMO[v];
  const set = async (nv: string) => {
    try { await api.put(`/leads/${ld.id}/termometro`, { valor: nv, obs }); toast.success(`Termômetro: ${TERMO[nv].rot}`); setAbrir(false); setObs(""); onChange?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (<>
    <View style={[s.row, { flexWrap: "wrap", gap: 4 }]}>
      <Pressable onPress={() => setAbrir(true)} style={{ backgroundColor: T.bg, borderRadius: 99, paddingHorizontal: 8, paddingVertical: 2 }} testID={testID}>
        <Text style={{ color: T.fg, fontFamily: F.bodyBold, fontSize: 11 }}>{T.ic} {T.rot}</Text></Pressable>
      {vencido(ld) && <Text style={{ backgroundColor: "#292524", color: "#fff", fontSize: 10, paddingHorizontal: 4, borderRadius: 4 }} testID={`${testID}-atualizar`}>Atualizar termômetro</Text>}
    </View>
    <Sheet visible={abrir} onClose={() => setAbrir(false)} title={`Termômetro · ${ld.nome}`} testID={`${testID}-menu`}>
      {["frio", "morno", "quente", "nao_avaliado"].map((k) => <Btn key={k} variant={k === v ? "primary" : "outline"} label={`${TERMO[k].ic} ${TERMO[k].rot}`} onPress={() => set(k)} testID={`${testID}-op-${k}`} />)}
      <Input label="Observação (opcional)" value={obs} onChange={setObs} testID={`${testID}-obs`} />
    </Sheet>
  </>);
}

export function TermoFiltro({ valor, onChange }: { valor: string; onChange: (v: string) => void }) {
  return (
    <View style={[s.row, { flexWrap: "wrap" }]} testID="crm-filtro-termo">
      {["", ...Object.keys(TERMO)].map((k) => <Chip key={k || "todos"} label={k ? `${TERMO[k].ic} ${TERMO[k].rot}` : "Termômetro: todos"} active={valor === k} onPress={() => onChange(k)} testID={`crm-filtro-termo-${k || "todos"}`} />)}
    </View>
  );
}

const CAMPOS = [["nome", "NOME *"], ["telefone", "TELEFONE *"], ["data", "DATA DE CADASTRO"], ["anotacao", "ANOTAÇÃO"], ["termometro", "TERMÔMETRO"]];
const SIT: any = { novo: "Nova", existente: "Já existente", outro: "Não importada", rejeitada: "Rejeitada" };

export function ImportarPlanilha({ onDone }: { onDone?: () => void }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [ler, setLer] = useState<any>(null);
  const [aba, setAba] = useState("");
  const [mapa, setMapa] = useState<any>({});
  const [corr, setCorr] = useState("");
  const [cors, setCors] = useState<any[]>([]);
  const [prods, setProds] = useState<any[]>([]);
  const [prod, setProd] = useState("");
  const [val, setVal] = useState<any>(null);
  const [fim, setFim] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const equipe = can("leads.importar_equipe");
  useEffect(() => { if (open && equipe) api.get("/importacao/corretores").then(setCors).catch(() => {}); }, [open]); // eslint-disable-line
  useEffect(() => { if (open) api.get("/importacao/produtos", corr ? { corretor_id: corr } : {}).then((r: any) => { setProds(r); setProd(""); }).catch((e) => toast.error(errMsg(e))); }, [open, corr]);
  const a = ler?.abas.find((x: any) => x.nome === aba);
  const escolher = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel", "text/csv", "text/comma-separated-values", "*/*"], copyToCacheDirectory: true });
    if (r.canceled) return;
    const f = r.assets[0];
    setBusy(true);
    try { const d = await uploadMany("/importacao/ler", {}, [{ uri: f.uri, name: f.name, mimeType: f.mimeType || undefined }], "arquivo"); setLer(d); setAba(d.abas[0]?.nome || ""); setMapa(d.abas[0]?.sugestao || {}); setVal(null); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const body = () => ({ tmp_id: ler.tmp_id, aba, mapa, produto_id: prod, corretor_id: corr || null });
  const run = async (fn: () => Promise<any>) => { setBusy(true); try { await fn(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); } };
  const fechar = () => { setOpen(false); setLer(null); setVal(null); setFim(null); setMapa({}); setCorr(""); };
  const linhas = (fim || val)?.linhas || [];
  const opts = (a?.colunas || []).map((c: string, j: number) => ({ value: String(j), label: c }));
  return (<>
    <Btn small variant="outline" label="Importar Planilha" icon={<FileSpreadsheet size={16} color={C.onSurface} />} onPress={() => setOpen(true)} testID="crm-importar-btn" />
    <Sheet visible={open} onClose={fechar} title="Importar leads por planilha" testID="importar-dialog">
      {!fim && <>
        <Btn variant="outline" label={ler ? `Arquivo: ${ler.arquivo}` : "Escolher arquivo (.xlsx, .xls, .csv)"} onPress={escolher} loading={busy} testID="importar-arquivo" />
        {ler?.abas.length > 1 && <Select label="Aba" value={aba} onChange={(v) => { setAba(v); setMapa(ler.abas.find((x: any) => x.nome === v)?.sugestao || {}); setVal(null); }} options={ler.abas.map((x: any) => ({ value: x.nome, label: x.nome }))} testID="importar-aba" />}
        {equipe && <Select label="Corretor de destino" value={corr} onChange={(v) => { setCorr(v); setVal(null); }} options={cors.map((c) => ({ value: c.id, label: c.name }))} placeholder="Eu mesmo" testID="importar-corretor" />}
        {a && <>
          <P muted>Cabeçalho na linha {a.cabecalho_linha} · {a.total} linha(s). Prévia: {a.previa.slice(0, 3).map((r: any) => r.join(" | ")).join(" ; ")}</P>
          {CAMPOS.map(([k, l]) => <Select key={k} label={l} value={mapa[k] != null ? String(mapa[k]) : ""} onChange={(v) => { setMapa({ ...mapa, [k]: v === "" ? undefined : Number(v) }); setVal(null); }} options={opts} placeholder="(não importar)" testID={`importar-map-${k}`} />)}
          <Select label="PRODUTO *" value={prod} onChange={(v) => { setProd(v); setVal(null); }} options={prods.map((p) => ({ value: p.id, label: p.nome }))} testID="importar-produto" />
          <Btn label="Validar" disabled={busy || !prod || mapa.nome == null || mapa.telefone == null} onPress={() => run(async () => setVal(await api.post("/importacao/validar", body())))} testID="importar-validar" />
        </>}
      </>}
      {(val || fim) && <Text style={[s.p, s.bold]} testID="importar-resumo">{fim ? `Concluída: ${fim.resumo.novos} importados, ${fim.resumo.existentes} já existentes, ${fim.resumo.erros} com erro` : val.mensagem}</Text>}
      {linhas.map((x: any) => <Text key={x.linha} style={[s.p, { color: x.status === "novo" ? C.success : x.status === "existente" ? C.onSurface : C.error }]} testID={`importar-linha-${x.linha}`}>
        L{x.linha} · {x.nome || "—"} · {x.telefone_e164 || x.telefone} · {SIT[x.status]}{x.motivo && x.status !== "existente" ? ` – ${x.motivo}` : ""}{x.avisos?.length ? ` (${x.avisos.join("; ")})` : ""}</Text>)}
      {val && !fim && <Btn label="CONFIRMAR IMPORTAÇÃO" disabled={busy || (!val.resumo.novos && !val.resumo.existentes)} onPress={() => run(async () => { setFim(await api.post("/importacao/confirmar", body())); onDone?.(); })} testID="importar-confirmar" />}
      {fim && <Btn variant="outline" label="Baixar relatório" onPress={() => openFile(`/importacoes/${fim.id}/relatorio`)} testID="importar-baixar-relatorio" />}
      {fim && !fim.desfeita && <Btn variant="danger" label="DESFAZER IMPORTAÇÃO" onPress={async () => { if (!(await confirm("Desfazer importação", "Só os leads sem movimentação serão removidos."))) return; run(async () => { const d = await api.post(`/importacoes/${fim.id}/desfazer`); toast.success(`${d.removidos} removido(s)`); setFim({ ...fim, desfeita: d }); onDone?.(); }); }} testID="importar-desfazer" />}
    </Sheet>
  </>);
}

export function ImportacaoCfg() {
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/importacao/config").then(setC).catch(() => {}); }, []);
  if (!c) return null;
  return (
    <View style={{ gap: 8 }} testID="importacao-cfg">
      <Input label="Máximo de linhas por importação" keyboardType="number-pad" value={String(c.max_linhas)} onChange={(v) => setC({ ...c, max_linhas: v })} testID="imp-cfg-max" />
      <Input label="Follow-ups de importados por dia útil" keyboardType="number-pad" value={String(c.fu_por_dia)} onChange={(v) => setC({ ...c, fu_por_dia: v })} testID="imp-cfg-fu" />
      <Input label="Lembrete do termômetro após (dias)" keyboardType="number-pad" value={String(c.termometro_dias)} onChange={(v) => setC({ ...c, termometro_dias: v })} testID="imp-cfg-termo" />
      <Btn label="Salvar" onPress={() => api.put("/importacao/config", c).then(() => toast.success("Parâmetros salvos")).catch((e) => toast.error(errMsg(e)))} testID="imp-cfg-salvar" />
    </View>
  );
}
