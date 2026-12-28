import { useEffect, useState } from "react";
import { Linking, Pressable, Text, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { brl, fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Card, Chip, Empty, H, Input, P, Select, Sheet, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { DistribuirBox } from "@/src/components/Distribuir";
import { avisarContato } from "@/src/contatoLead";
import { CanalResultado } from "@/src/components/FuCanal";

const SUP = ["SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"];
const fmtBR = (v: any) => (v === "" || v == null || Number.isNaN(Number(v)) ? "" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

/** Campo de moeda R$: dígitos entram pela direita, sem travar; guarda o número normalizado ("149963.48"). */
export function MoneyInput({ label, value, onChange, testID, style, editable }: { label?: string; value: any; onChange: (v: string) => void; testID?: string; style?: any; editable?: boolean }) {
  const muda = (t: string) => { const d = t.replace(/\D/g, "").replace(/^0+(?=\d)/, ""); onChange(d ? String(Number(d) / 100) : ""); };
  return <Input style={style} label={label} editable={editable} keyboardType="number-pad" value={value === "" || value == null ? "" : `R$ ${fmtBR(value)}`} placeholder="R$ 0,00" onChange={muda} testID={testID} />;
}
export const converter = (v: any, de: string, base?: number) => {
  const x = Number(String(v ?? "").replace(",", "."));
  if (v === "" || v == null || Number.isNaN(x) || !base) return "";
  return de === "pct" ? String(Math.round(base * x) / 100) : String(Math.round((x / base) * 1000000) / 10000);
};

export function TransferirBox({ ids, leads = [], onDone, testID = "transferir-lead-btn" }: { ids: string[]; leads?: any[]; onDone?: () => void; testID?: string }) {
  const { can, user } = useAuth();
  const [open, setOpen] = useState(false);
  const [dest, setDest] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [f, setF] = useState<any>({ corretor_id: "", motivo: "", levar_agenda: true });
  if (!can("leads.transferir") || !SUP.includes(user?.role)) return null;
  const c = dest.find((x) => x.id === f.corretor_id);
  const prods = [...new Set(leads.map((l) => l.produto?.id).filter(Boolean))];
  const naoVende = c && c.produto?.modo === "focado" && prods.some((p) => !(c.produto.itens || []).includes(p));
  const og = [...new Set(leads.map((l) => dest.find((x) => x.id === l.corretor_id)?.gerente_id).filter(Boolean))];
  const mesma = c && og.length === 1 && og[0] === c.gerente_id && leads.every((l) => l.corretor_id);
  const ir = async () => { try { const d = await api.post("/leads/transferir", { lead_ids: ids, ...f }); toast.success(`${d.transferidos} lead(s) transferido(s)`); setOpen(false); onDone?.(); } catch (e) { toast.error(errMsg(e)); } };
  return (<>
    <Btn small variant="outline" label="Transferir lead" disabled={!ids.length} onPress={() => { setOpen(true); api.get("/leads-transferir/destinos").then(setDest).catch((e) => toast.error(errMsg(e))); }} testID={testID} />
    <Sheet visible={open} onClose={() => setOpen(false)} title={`Transferir ${ids.length} lead(s)`} testID="transferir-dialog">
      <Input value={q} onChange={setQ} placeholder="Buscar corretor…" testID="transferir-busca" />
      {dest.filter((x) => !q || x.name.toLowerCase().includes(q.toLowerCase())).map((x) => (
        <Pressable key={x.id} onPress={() => setF({ ...f, corretor_id: x.id })} testID={`transferir-destino-${x.id}`} style={{ borderWidth: 1, borderRadius: 10, padding: 8, borderColor: f.corretor_id === x.id ? C.accent : C.border }}>
          <Text style={[s.p, s.bold]}>{x.name}</Text><Text style={[s.p, s.muted, { fontSize: 12 }]}>{x.produtos}</Text></Pressable>))}
      {naoVende && <Text style={[s.p, { color: C.warning }]} testID="transferir-aviso-produto">Este corretor não vende o produto de interesse do lead.</Text>}
      {!!c && <P muted testID="transferir-equipe">{mesma ? "Mesma equipe – o corretor de destino não saberá a origem" : "Equipes diferentes – os corretores de origem e destino serão avisados"}</P>}
      <Input label="Motivo (opcional)" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testID="transferir-motivo" />
      <Toggle label="Transferir também os agendamentos e follow-ups futuros" value={f.levar_agenda} onChange={(v: boolean) => setF({ ...f, levar_agenda: v })} testID="transferir-levar-agenda" />
      <Btn label={`Transferir para ${c?.name || "…"}`} disabled={!f.corretor_id} onPress={ir} testID="transferir-confirmar" />
    </Sheet>
  </>);
}

export function ColunaTodos({ cfg, corretores, width, onOpen, reload, rev, termo = "", passa = () => true }: { cfg: any; corretores: any[]; width: number; onOpen: (l: any) => void; reload: () => void; rev?: any; termo?: string; passa?: (l: any) => boolean }) {
  const [itens, setItens] = useState<any[] | null>(null);
  const [f, setF] = useState<any>({ corr: [], st: [], q: "" });
  const [sel, setSel] = useState<string[]>([]);
  const load = () => api.get("/crm/todos").then(setItens).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [rev]); // eslint-disable-line
  if (!itens) return null;
  const dg = (x: string) => x.replace(/\D/g, "");
  const vis = itens.filter((l) => passa(l) && (!termo || (l.termometro?.valor || "nao_avaliado") === termo) && (!f.corr.length || f.corr.includes(l.corretor_id || "_sem")) && (!f.st.length || f.st.includes(l.crm_etapa)) && (!f.q || l.nome.toLowerCase().includes(f.q.toLowerCase()) || (!!dg(f.q) && dg(l.telefone || "").includes(dg(f.q)))));
  const tg = (k: string, v: string) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x: string) => x !== v) : [...f[k], v] });
  const fim = () => { setSel([]); load(); reload(); };
  return (
    <View style={{ width, backgroundColor: C.surface, borderRadius: 18, padding: 10, gap: 6, borderWidth: 2, borderColor: C.accent, alignSelf: "flex-start" }} testID="crm-coluna-todos">
      <Text style={[s.p, s.bold]} testID="crm-todos-titulo">TODOS ({vis.length})</Text>
      <Input value={f.q} onChange={(v) => setF({ ...f, q: v })} placeholder="Nome ou telefone" testID="crm-todos-busca" />
      <Text style={[s.p, { fontSize: 12 }]}>Corretor:</Text>
      <View style={[s.row, { flexWrap: "wrap" }]}>{[{ id: "_sem", name: "Sem corretor" }, ...corretores].map((c) => <Chip key={c.id} label={c.name} active={f.corr.includes(c.id)} onPress={() => tg("corr", c.id)} testID={`crm-todos-corr-${c.id}`} />)}</View>
      <Text style={[s.p, { fontSize: 12 }]}>Status/etapa:</Text>
      <View style={[s.row, { flexWrap: "wrap" }]}>{cfg.colunas.map((c: any) => <Chip key={c.id} label={c.nome} active={f.st.includes(c.id)} onPress={() => tg("st", c.id)} testID={`crm-todos-st-${c.id}`} />)}</View>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Chip label="Limpar filtros" onPress={() => setF({ corr: [], st: [], q: "" })} testID="crm-todos-limpar" />
        <Chip label="Selecionar todos os filtrados" onPress={() => setSel(vis.map((l) => l.id))} testID="crm-todos-sel-todos" />
      </View>
      {sel.length > 0 && <Card testID="crm-todos-acoes"><Text style={s.bold}>{sel.length} selecionado(s)</Text>
        <DistribuirBox ids={sel} onDone={fim} testID="crm-todos-atribuir" />
        <TransferirBox ids={sel} leads={itens.filter((l) => sel.includes(l.id))} onDone={fim} testID="crm-todos-transferir" /></Card>}
      {vis.slice(0, 300).map((l) => (
        <View key={l.id} style={{ flexDirection: "row", gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 8 }} testID={`crm-todos-card-${l.id}`}>
          <Pressable onPress={() => setSel(sel.includes(l.id) ? sel.filter((x) => x !== l.id) : [...sel, l.id])} testID={`crm-todos-check-${l.id}`} style={{ width: 22, height: 22, borderRadius: 4, borderWidth: 2, borderColor: C.accent, backgroundColor: sel.includes(l.id) ? C.accent : "transparent" }} />
          <Pressable style={{ flex: 1 }} onPress={() => (l.corretor_id ? onOpen(l) : toast.info("Lead aguardando distribuição"))}>
            <Text style={[s.p, s.bold]}>{l.nome}</Text><Text style={[s.p, s.muted, { fontSize: 12 }]}>{l.corretor_nome || "Sem corretor"} · {cfg.colunas.find((c: any) => c.id === l.crm_etapa)?.nome}</Text></Pressable>
        </View>))}
    </View>
  );
}

export function FuPadraoBox({ ld, reload }: { ld: any; reload?: () => void }) {
  const [d, setD] = useState<any>(null);
  const [txt, setTxt] = useState("");
  const [nova, setNova] = useState("");
  const [canal, setCanal] = useState("");
  const [res, setRes] = useState("");
  const load = () => api.get(`/crm/leads/${ld.id}/fu-padrao`).then((r: any) => { setD(r); setTxt(r.texto || ""); }).catch(() => {});
  useEffect(() => { load(); }, [ld.id]); // eslint-disable-line
  if (!d?.ativo) return null;
  const contatar = (tipo: "whatsapp" | "ligacao") => { setCanal(tipo); avisarContato(ld.id, tipo, reload); };
  const acao = async (acao: string, extra: any = {}) => {
    if (acao !== "reagendar" && !canal) return toast.error("Informe o CANAL UTILIZADO");
    if (acao === "concluido" && !res) return toast.error("Informe o RESULTADO DO CONTATO");
    try { const r = await api.post(`/crm/leads/${ld.id}/fu-padrao`, { acao, texto: txt, canal, resultado: res, ...extra }); toast.success(r.proximo ? `Próximo: ${fmtDateTime(r.proximo)}` : "Registrado"); setCanal(""); setRes(""); load(); reload?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card style={d.atrasado ? { borderColor: C.error, borderWidth: 2 } : undefined} testID="fu-padrao-box">
      <Text style={s.bold}>Follow-up padrão – etapa {d.etapa_n} · {d.canal_nome}</Text>
      {d.atrasado && <Text style={{ color: C.error, fontWeight: "700" }} testID="fu-padrao-atrasado">Follow-up atrasado</Text>}
      <P muted>Previsto para {fmtDateTime(d.previsto)}</P>
      <Input multiline value={txt} onChange={setTxt} testID="fu-padrao-texto" />
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Btn small label="Enviar pelo WhatsApp" onPress={() => { contatar("whatsapp"); Linking.openURL(`https://wa.me/55${d.telefone.replace(/^55/, "")}?text=${encodeURIComponent(txt)}`); }} testID="fu-padrao-whatsapp" />
        <Btn small variant="outline" label="Ligar" onPress={() => { contatar("ligacao"); Linking.openURL(`tel:${d.telefone}`); }} testID="fu-padrao-ligar" />
        <Btn small variant="outline" label="Copiar texto" onPress={async () => { await Clipboard.setStringAsync(txt); toast.success("Texto copiado"); }} testID="fu-padrao-copiar" />
      </View>
      <CanalResultado canal={canal} setCanal={setCanal} resultado={res} setResultado={setRes} prefix="fu-padrao" />
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Btn small variant="outline" label="Concluído" onPress={() => acao("concluido")} testID="fu-padrao-concluido" />
        <Btn small variant="outline" label="Não consegui contato" onPress={() => acao("sem_contato")} testID="fu-padrao-sem-contato" />
      </View>
      <Input label="Reagendar (dd/mm/aaaa hh:mm)" value={nova} onChange={setNova} testID="fu-padrao-nova-data" />
      <Btn small variant="outline" label="Reagendar" disabled={!/^\d{2}\/\d{2}\/\d{4} \d{2}:\d{2}$/.test(nova)} testID="fu-padrao-reagendar"
        onPress={() => { const [dt, h] = nova.split(" "); const [dd, mm, aa] = dt.split("/"); acao("reagendar", { data: new Date(`${aa}-${mm}-${dd}T${h}:00`).toISOString() }); }} />
    </Card>
  );
}

export function FollowupPadraoCfg() {
  const { can } = useAuth();
  const [d, setD] = useState<any>(null);
  const [prods, setProds] = useState<any[]>([]);
  useEffect(() => { api.get("/config/followup-padrao").then(setD).catch(() => {}); api.get("/produtos").then(setProds).catch(() => {}); }, []);
  if (!d) return null;
  const pode = can("followup.config");
  const seqs = d.sequencias;
  const setS = (i: number, p: any) => setD({ ...d, sequencias: seqs.map((x: any, j: number) => (j === i ? { ...x, ...p } : x)) });
  const setE = (i: number, k: number, p: any) => setS(i, { etapas: seqs[i].etapas.map((e: any, j: number) => (j === k ? { ...e, ...p } : e)) });
  const mov = (i: number, k: number, dz: number) => { const es = [...seqs[i].etapas]; const t = k + dz; if (t < 0 || t >= es.length) return; [es[k], es[t]] = [es[t], es[k]]; setS(i, { etapas: es }); };
  const salvar = async () => { try { await api.put("/config/followup-padrao", { sequencias: seqs }); toast.success("Follow-up padrão salvo"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="fu-padrao-cfg">
      <H>Follow-up padrão</H>
      <P muted>Prazos contados a partir do dia em que o lead entra em follow-up. Campos: {d.campos.join(", ")}.</P>
      {seqs.map((sq: any, i: number) => (
        <View key={sq.id || i} style={{ gap: 6, borderTopWidth: 1, borderTopColor: C.border, paddingTop: 8 }} testID={`fu-seq-${i}`}>
          <Input label="Nome" value={sq.nome} onChange={(v) => setS(i, { nome: v })} testID={`fu-seq-${i}-nome`} />
          <Select label="Produto" value={sq.produto_id || ""} onChange={(v) => setS(i, { produto_id: v || null })} options={prods.map((p) => ({ value: p.id, label: p.nome }))} placeholder="Todos (geral)" testID={`fu-seq-${i}-produto`} />
          <Toggle label="Sequência ativa" value={sq.ativo} onChange={(v: boolean) => setS(i, { ativo: v })} testID={`fu-seq-${i}-ativo`} />
          {sq.etapas.map((e: any, k: number) => (
            <View key={e.id || k} style={{ borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 8, gap: 4 }} testID={`fu-seq-${i}-etapa-${k}`}>
              <Text style={s.bold}>Etapa {k + 1}</Text>
              <View style={s.row}><Input style={s.flex} label="Dias" keyboardType="number-pad" value={String(e.dias)} onChange={(v) => setE(i, k, { dias: v })} testID={`fu-e-${i}-${k}-dias`} />
                <Input style={s.flex} label="Horário" value={e.hora} onChange={(v) => setE(i, k, { hora: v })} testID={`fu-e-${i}-${k}-hora`} /></View>
              <Select label="Canal" value={e.canal} onChange={(v) => setE(i, k, { canal: v })} allowEmpty={false} options={Object.entries(d.canais).map(([v, l]: any) => ({ value: v, label: l }))} testID={`fu-e-${i}-${k}-canal`} />
              <Input label="Texto padrão" multiline value={e.texto} onChange={(v) => setE(i, k, { texto: v })} testID={`fu-e-${i}-${k}-texto`} />
              <Toggle label="Etapa ativa" value={e.ativo} onChange={(v: boolean) => setE(i, k, { ativo: v })} testID={`fu-e-${i}-${k}-ativo`} />
              {pode && <View style={s.row}><Chip label="↑" onPress={() => mov(i, k, -1)} testID={`fu-e-${i}-${k}-subir`} /><Chip label="↓" onPress={() => mov(i, k, 1)} testID={`fu-e-${i}-${k}-descer`} />
                <Chip label="Excluir" onPress={() => setS(i, { etapas: sq.etapas.filter((_: any, j: number) => j !== k) })} testID={`fu-e-${i}-${k}-excluir`} /></View>}
            </View>))}
          {pode && <Btn small variant="outline" label="Incluir etapa" onPress={() => setS(i, { etapas: [...sq.etapas, { dias: 1, hora: "09:00", canal: "whatsapp", texto: "", ativo: true }] })} testID={`fu-seq-${i}-add-etapa`} />}
          {pode && (sq.produto_id || sq.etapa) && <Btn small variant="ghost" label="Excluir sequência" onPress={() => setD({ ...d, sequencias: seqs.filter((_: any, j: number) => j !== i) })} testID={`fu-seq-${i}-excluir`} />}
        </View>))}
      {pode && <Btn variant="outline" label="Nova sequência (produto)" onPress={() => setD({ ...d, sequencias: [...seqs, { nome: "Nova sequência", produto_id: prods[0]?.id || null, etapa: null, ativo: true, etapas: [{ dias: 1, hora: "09:00", canal: "whatsapp", texto: "", ativo: true }] }] })} testID="fu-seq-add" />}
      {pode && <Btn label="Salvar" onPress={salvar} testID="fu-padrao-salvar" />}
    </Card>
  );
}

export function FollowupsPainel({ abrir }: { abrir?: (l: any) => void }) {
  const [rel, setRel] = useState<any>(null);
  const [atr, setAtr] = useState<any[]>([]);
  useEffect(() => { api.get("/followups/relatorio").then(setRel).catch(() => {}); api.get("/followups/atrasados").then(setAtr).catch(() => {}); }, []);
  const K: [string, string][] = [["previstos", "Previstos"], ["realizados", "Realizados"], ["atrasados", "Atrasados"], ["reagendados", "Reagendados"], ["realizados_padrao", "Do padrão"], ["realizados_corretor", "Do corretor"]];
  return (<>
    <Card testID="fu-relatorio"><H>Relatório de Follow-ups</H>
      {(rel?.linhas || []).map((r: any) => <Text key={r.corretor_id} style={s.p} testID={`fu-rel-${r.corretor_id}`}><Text style={s.bold}>{r.corretor_nome}</Text> · {K.map(([k, l]) => `${l} ${r[k]}`).join(" · ")}</Text>)}
      {rel && <Text style={[s.p, s.bold]} testID="fu-rel-total">Total · {K.map(([k, l]) => `${l} ${rel.total[k]}`).join(" · ")}</Text>}</Card>
    <Card testID="fu-atrasados"><H>Follow-ups atrasados</H>
      {!atr.length ? <Empty>Nenhum follow-up atrasado.</Empty> : atr.map((c) => <View key={c.corretor_id}><Text style={s.bold}>{c.corretor_nome} ({c.leads.length})</Text>
        {c.leads.map((l: any) => <Pressable key={l.id} onPress={() => abrir?.(l)}><Text style={[s.p, { color: C.error }]} testID={`fu-atrasado-${l.id}`}>{l.nome} · {fmtDateTime(l.proximo_followup)} · {l.origem === "padrao" ? "padrão" : "do corretor"}</Text></Pressable>)}</View>)}</Card>
  </>);
}

const ROT: Record<string, string> = { roletas: "Roletas só deste produto (apagadas)", roletas_mantidas: "Roletas de mais produtos (mantidas, só sai este produto)",
  escalas: "Escalas só deste produto (apagadas, com os plantões)", escalas_mantidas: "Escalas de mais produtos (mantidas, saem os plantões deste produto)", locais_plantao: "Locais de plantão do produto" };

export function ProdutoAcoes({ l, onDone }: { l: any; onDone?: (r: any) => void }) {
  const { can } = useAuth();
  const [imp, setImp] = useState<any>(null);
  const [dlg, setDlg] = useState("");
  const [f, setF] = useState({ motivo: "", confirmacao: "" });
  useEffect(() => { if (can("produtos.excluir")) api.get(`/loteamentos/${l.id}/impacto`).then(setImp).catch(() => {}); }, [l.id]); // eslint-disable-line
  if (!can("produtos.excluir") || !imp) return null;
  const run = async () => { try { const r = await api.post(`/loteamentos/${l.id}/${dlg}`, f); toast.success(dlg === "excluir" ? "Produto excluído" : dlg === "desativar" ? "Produto desativado" : "Produto reativado"); setDlg(""); onDone?.(r); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="produto-acoes">
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Btn small variant="outline" label={imp.desativado ? "Reativar produto" : "Desativar produto"} onPress={() => setDlg(imp.desativado ? "reativar" : "desativar")} testID={imp.desativado ? "produto-reativar-btn" : "produto-desativar-btn"} />
        <Btn small variant="danger" label="Excluir produto" disabled={!imp.pode_excluir} onPress={() => setDlg("excluir")} testID="produto-excluir-btn" />
      </View>
      {!!imp.bloqueio && <Text style={[s.p, { color: C.error }]} testID="produto-excluir-bloqueio">{imp.bloqueio}</Text>}
      <Sheet visible={!!dlg} onClose={() => setDlg("")} title={dlg === "excluir" ? `Excluir o produto ${imp.nome}?` : dlg === "desativar" ? `Desativar ${imp.nome}` : `Reativar ${imp.nome}`} testID="produto-dialog">
        {dlg === "excluir" && <View style={{ borderWidth: 2, borderColor: C.error, borderRadius: 10, padding: 8, backgroundColor: "#FEF2F2" }} testID="produto-impacto">
          <Text style={[s.bold, { color: C.error }]}>Será apagado definitivamente:</Text>
          {Object.entries(imp.contagem).map(([k, v]: any) => <Text key={k} style={[s.p, { color: C.error }]} testID={`impacto-${k}`}>{ROT[k] || k.replace(/_/g, " ")}: {v}</Text>)}</View>}
        <Input label={dlg === "excluir" ? "Motivo (obrigatório)" : "Motivo"} value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testID="produto-motivo" />
        {dlg === "excluir" && <Input label="Digite EXCLUIR" value={f.confirmacao} onChange={(v) => setF({ ...f, confirmacao: v })} testID="produto-confirmacao" />}
        <Btn label="Confirmar" variant={dlg === "excluir" ? "danger" : "primary"} disabled={dlg === "excluir" && (!f.motivo.trim() || f.confirmacao !== "EXCLUIR")} onPress={run} testID="produto-confirmar" />
      </Sheet>
    </Card>
  );
}

export function LeadsMantidos({ eid }: { eid: string }) {
  const [d, setD] = useState<any>(null);
  const [sel, setSel] = useState<string[]>([]);
  const load = () => api.get(`/produtos-excluidos/${eid}/leads`).then((r: any) => { setD(r); setSel([]); }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [eid]); // eslint-disable-line
  if (!d) return null;
  return (
    <Card testID="leads-mantidos"><H>Produto {d.produto} excluído – leads mantidos</H>
      {!d.leads.length && <Empty>Nenhum lead pendente.</Empty>}
      {d.leads.map((l: any) => <Pressable key={l.id} onPress={() => setSel(sel.includes(l.id) ? sel.filter((x) => x !== l.id) : [...sel, l.id])} testID={`mantido-${l.id}`}>
        <Text style={[s.p, sel.includes(l.id) && s.bold]}>{sel.includes(l.id) ? "☑" : "☐"} {l.nome} · {l.produto?.nome} · {l.corretor_nome || "Sem corretor"}{l.corretor_nao_vende ? " · Corretor atual não vende este produto" : ""}</Text></Pressable>)}
      {sel.length > 0 && <DistribuirBox ids={sel} onDone={load} testID="mantidos-atribuir" />}
    </Card>
  );
}
export { brl };
