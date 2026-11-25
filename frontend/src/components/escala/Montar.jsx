import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Wand2, Send, Save, Trash2, Plus, CheckCircle2, CalendarX } from "lucide-react";
import { indisponivel } from "@/lib/indisp";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { addDays, br, DIAS, hoje, inicioSemana, range } from "@/lib/escala";
import { Card, NativeSelect, TextField } from "@/components/Kit";
import { Grade } from "@/components/escala/EscalaGeral";
import { TurnoStats } from "@/components/escala/Turnos";
import { EscalasSalvas, publicarEscala } from "@/components/escala/Salvas";
import { ExcluirEscala, podeExcluir } from "@/components/escala/Excluir";
import { useAuth } from "@/context/Auth";
import { comConfirmacao, Restricoes } from "@/components/escala/Regras";
import { PreencherVaga, ResumoGeracao } from "@/components/escala/Vagas";
import { GradeManual, ValidacaoPainel } from "@/components/escala/GradeManual";
import { Button } from "@/components/ui/button";
import { DateField } from "@/components/Inputs";
import { DiagnosticoGeracao } from "@/components/escala/Diagnostico";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { erroEscala } from "@/components/escala/ErroEscala";
import { PendentesBanner, usePendentes } from "@/components/escala/Pendentes";
import { Conformidade } from "@/components/escala/Conformidade";
import { ProdutoLocal } from "@/components/escala/ProdutoLocal";

const TIPOS = { fixo: "Plantão fixo", recorrente: "Plantão recorrente", adicional: "Adicional livre (por semana)", periodo: "Preferência de período", indisponivel: "Indisponibilidade (De/Até – antiga)", limite: "Limite máximo" };

// Percentual do período: N plantões × % arredondado para baixo no período escolhido; o resto no outro
function PrevPct({ r, pls }) {
  const pc = Math.max(1, Math.min(100, Number(r.percentual) || 100));
  const n = pls.length, x = Math.floor((n * pc) / 100);
  const [m, t] = r.periodo === "tarde" ? [n - x, x] : [x, n - x];
  const rm = pls.filter((p) => p.turno === "manha").length, rt = pls.filter((p) => p.turno === "tarde").length;
  const seq = Array.from({ length: n }, (_, k) => (Math.floor(((k + 1) * (n - x)) / n) > Math.floor((k * (n - x)) / n) ? (r.periodo === "tarde" ? "M" : "T") : (r.periodo === "tarde" ? "T" : "M"))).join(" ");
  return <span className="pb-2 text-xs" data-testid={`regra-pct-previa-${r.corretor_id}`}>Com {n} plantões: {m} manhã / {t} tarde{n ? <span className="ml-1 font-mono text-muted-foreground" title="Distribuição uniforme ao longo do período">({seq})</span> : null}{n ? <b className={rm !== m || rt !== t ? " text-amber-700" : " text-emerald-700"}> · realizado Manhã {rm}/{m} – Tarde {rt}/{t}</b> : null}</span>;
}

function Regra({ r, locais, onChange, onRemove, i, pls = [] }) {
  const s = (k) => (v) => onChange({ ...r, [k]: v });
  const lc = locais.find((x) => x.id === r.local_id);
  const sel = (label, k, opts, w = "w-36") => <NativeSelect label={label} value={r[k] ?? ""} onChange={s(k)} options={opts} className={w} testid={`regra-${i}-${k}`} />;
  return (
    <div className="flex flex-wrap items-end gap-2 rounded-lg border p-2" data-testid={`regra-${i}`}>
      <span className="pb-2 text-xs font-semibold">{TIPOS[r.tipo]}</span>
      {["fixo", "recorrente"].includes(r.tipo) && <>
        {sel("Dia", "dia_semana", DIAS.map((d, j) => ({ value: String(j), label: d })), "w-24")}
        {sel("Local", "local_id", locais.map((x) => ({ value: x.id, label: x.nome })), "w-44")}
        {lc && sel("Período", "periodo_id", lc.periodos.map((x) => ({ value: x.id, label: x.nome })), "w-28")}
      </>}
      {r.tipo === "recorrente" && <>{sel("Frequência", "frequencia", [{ value: "semanal", label: "Semanal" }, { value: "quinzenal", label: "A cada 15 dias" }, { value: "mensal", label: "Mensal" }])}
        <DateField label="A partir de" value={r.data_ref} onChange={s("data_ref")} className="w-40" testid={`regra-${i}-ref`} /></>}
      {r.tipo === "adicional" && <TextField label="Plantões extras/semana" type="number" value={r.qtd} onChange={(v) => s("qtd")(Number(v))} className="w-32" testid={`regra-${i}-qtd`} />}
      {r.tipo === "periodo" && <>{sel("Período", "periodo", [{ value: "manha", label: "Manhã" }, { value: "tarde", label: "Tarde" }])}
        {r.periodo && <><TextField label="Percentual dos plantões neste período" type="number" value={r.percentual ?? 100} onChange={(v) => s("percentual")(v === "" ? "" : Math.max(1, Math.min(100, Number(v))))} className="w-72" testid={`regra-${i}-pct`} /><PrevPct r={r} pls={pls} /></>}</>}
      {r.tipo === "indisponivel" && <><DateField label="De" value={r.data_inicio} onChange={s("data_inicio")} className="w-40" testid={`regra-${i}-de`} />
        <DateField label="Até" value={r.data_fim} onChange={s("data_fim")} className="w-40" testid={`regra-${i}-ate`} /></>}
      {r.tipo === "limite" && <><TextField label="Máx. no período" type="number" value={r.max_periodo} onChange={(v) => s("max_periodo")(v ? Number(v) : "")} className="w-28" testid={`regra-${i}-maxp`} />
        <TextField label="Máx. por semana" type="number" value={r.max_semana} onChange={(v) => s("max_semana")(v ? Number(v) : "")} className="w-28" testid={`regra-${i}-maxs`} /></>}
      <Button size="icon" variant="ghost" onClick={onRemove} data-testid={`regra-${i}-rem`}><Trash2 className="h-4 w-4" /></Button>
    </div>
  );
}

// dias do período da escala em que o corretor está indisponível (em algum local da escala)
export const diasIndisp = (rs, cfg) => (cfg.inicio && cfg.fim && cfg.inicio <= cfg.fim ? range(cfg.inicio, cfg.fim) : []).filter((d) => (cfg.local_ids.length ? cfg.local_ids : [null]).some((lid) => indisponivel(rs, d, lid ?? undefined)));

function Participante({ c, cfg, setCfg, locais, indisps = [], escopo, onIndisp, pls = [] }) {
  const on = cfg.participantes.includes(c.id);
  const [ind, setInd] = useState(false);
  const di = diasIndisp(indisps.filter((r) => r.corretor_id === c.id), cfg);
  const focoFora = c.produto?.modo === "focado" ? locais.filter((l) => cfg.local_ids.includes(l.id) && l.empreendimento_id && !(c.produto.itens || []).includes(l.empreendimento_id)) : [];
  const regras = cfg.regras.map((r, i) => [r, i]).filter(([r]) => r.corretor_id === c.id);
  const set = (k, v) => setCfg((x) => ({ ...x, [k]: v }));
  const exc = (lid) => `${c.id}|${lid}`;
  return (
    <div className="rounded-lg border p-3" data-testid={`part-${c.id}`}>
      <div className="flex flex-wrap items-center gap-3">
        <Checkbox checked={on} onCheckedChange={(v) => set("participantes", v ? [...cfg.participantes, c.id] : cfg.participantes.filter((x) => x !== c.id))} data-testid={`part-check-${c.id}`} />
        <b className="text-sm">{c.name}</b>{di.length > 0 && <span title={`Indisponível: ${di.map(br).join(", ")}`} className="cursor-help text-red-700" data-testid={`part-indisp-icone-${c.id}`}><CalendarX className="h-4 w-4" /></span>}<span className="text-xs text-muted-foreground">{c.produto?.modo === "focado" ? "Focado" : "Todos"}</span>
        {on && cfg.modo === "personalizado" && <>
          <span className="text-xs">peso</span><Input className="h-7 w-16" type="number" value={cfg.pesos[c.id] ?? 1} onChange={(e) => set("pesos", { ...cfg.pesos, [c.id]: Number(e.target.value) })} data-testid={`part-peso-${c.id}`} />
          <span className="text-xs">ou qtd.</span><Input className="h-7 w-16" type="number" value={cfg.quantidades[c.id] ?? ""} onChange={(e) => set("quantidades", { ...cfg.quantidades, [c.id]: e.target.value === "" ? "" : Number(e.target.value) })} data-testid={`part-qtd-${c.id}`} /></>}
        {on && <select className="ml-auto h-7 rounded-md border text-xs" value="" onChange={(e) => { const v = e.target.value; if (v === "indisponivel") setInd(true); else if (v) set("regras", [...cfg.regras, { corretor_id: c.id, tipo: v, frequencia: "semanal", ...(v === "periodo" ? { percentual: 100 } : {}) }]); }} data-testid={`part-addregra-${c.id}`}>
          <option value="">+ REGRA…</option>{Object.entries(TIPOS).map(([k, l]) => <option key={k} value={k}>{k === "indisponivel" ? "Indisponibilidade" : l}</option>)}</select>}
      </div>
      {on && focoFora.map((l) => (
        <label key={l.id} className="mt-2 flex items-center gap-2 text-xs text-amber-800" data-testid={`part-focado-${c.id}-${l.id}`}>
          <Checkbox checked={cfg.excecoes.includes(exc(l.id))} onCheckedChange={(v) => set("excecoes", v ? [...cfg.excecoes, exc(l.id)] : cfg.excecoes.filter((x) => x !== exc(l.id)))} />
          Focado: não atende {l.nome}. Marque para confirmar a exceção e permitir plantão lá.
        </label>
      ))}
      {ind && <div className="mt-2 rounded-lg border p-2" data-testid={`part-indisp-secao-${c.id}`}><div className="flex justify-end"><Button size="sm" variant="ghost" className="h-6 text-xs" onClick={() => setInd(false)} data-testid={`part-indisp-fechar-${c.id}`}>Fechar</Button></div><Restricoes corretorId={c.id} escopo={escopo} onChange={onIndisp} /></div>}
      {on && regras.length > 0 && <div className="mt-2 space-y-2">{regras.map(([r, i]) => <Regra key={i} i={i} r={r} pls={pls.filter((p) => p.corretor_id === c.id && ["manha", "tarde"].includes(p.turno))} locais={locais.filter((l) => cfg.local_ids.includes(l.id))}
        onChange={(nr) => set("regras", cfg.regras.map((x, j) => (j === i ? nr : x)))} onRemove={() => set("regras", cfg.regras.filter((_, j) => j !== i))} />)}</div>}
    </div>
  );
}

function AjustePlantao({ p, cors, onClose, onDone }) {
  const [uid, setUid] = useState(p.corretor_id || "");
  const salvar = async () => { try { await comConfirmacao((x) => api.put(`/plantoes/${p.id}`, { corretor_id: uid || null, ...x })); onDone(); } catch (e) { erroEscala(e); } };
  const excluir = async () => { try { await comConfirmacao((x) => api.delete(`/plantoes/${p.id}`, { params: x.confirmar ? { confirmar: true } : {} })); onDone(); } catch (e) { erroEscala(e); } };
  return (
    <Dialog open onOpenChange={onClose}><DialogContent data-testid="ajuste-dialog">
      <DialogHeader><DialogTitle>{p.local_nome} · {br(p.data)} · {p.periodo_nome}</DialogTitle></DialogHeader>
      <NativeSelect label="Corretor" value={uid} onChange={setUid} options={cors.map((c) => ({ value: c.id, label: c.name }))} placeholder="(vago)" testid="ajuste-corretor" />
      <div className="flex gap-2"><Button onClick={salvar} data-testid="ajuste-salvar">Salvar</Button><Button variant="outline" onClick={excluir} data-testid="ajuste-excluir">Excluir vaga</Button></div>
    </DialogContent></Dialog>
  );
}

const SIT = { rascunho: "Rascunho", alteracao: "Publicada – alterações pendentes", publicada: "Publicada" };
const CAMPOS_CFG = ["nome", "inicio", "fim", "local_ids", "participantes", "modo", "pesos", "quantidades", "regras", "excecoes"];
const doEsc = (e) => ({ ...CFG0(), ...Object.fromEntries(CAMPOS_CFG.filter((k) => e[k] != null).map((k) => [k, e[k]])) });

function ParametrosUsados({ p }) {
  if (!p) return null;
  const qtd = (l) => Object.entries(l.qtd || {}).map(([d, v]) => `${DIAS[d] || d}: ${Object.values(v).join("/")}`).join(" · ");
  return (
    <details open={!!p.previa} className="rounded-lg border bg-secondary/40 p-3 text-xs" data-testid="montar-parametros">
      <summary className="cursor-pointer font-semibold">Parâmetros e regras usados {p.previa ? "(parâmetros atuais do local)" : p.atuais ? "(escala antiga: mostrando a configuração atual)" : `(gravados em ${new Date(p.em).toLocaleString("pt-BR")})`}</summary>
      <p className="mt-2">Evitar duplas consecutivas: <b>{p.regra_dupla ? "ligado" : "desligado"}</b> · Evitar dias consecutivos: <b>{p.regra_consecutivo ? "ligado" : "desligado"}</b></p>
      {(p.locais || []).map((l) => <p key={l.id} data-testid={`montar-param-local-${l.id}`}><b>{l.nome}</b> (prioridade {l.prioridade || "—"}) · dias: {(l.dias || []).map((d) => DIAS[d]).join(", ")} · turnos: {(l.periodos || []).map((x) => `${x.nome} ${x.inicio}–${x.fim} (${x.vagas})`).join(", ")}{qtd(l) && ` · por dia: ${qtd(l)}`}</p>)}
      {(p.excecoes_qtd || []).length > 0 && <p>Exceções de quantidade: {p.excecoes_qtd.map((x) => `${x.inicio ? br(x.inicio) : ""}${x.fim ? `–${br(x.fim)}` : ""} ${x.qtd ?? ""} ${x.motivo || ""}`).join("; ")}</p>}
      <p className="mt-1 text-muted-foreground">Turnos, quantidades e exceções são alterados nas abas "Locais e parâmetros" e "Exceções de quantidade"; use "Gerar novamente" para aplicar.</p>
    </details>
  );
}

function Regerar({ esc, onClose, onOk }) {
  const [so, setSo] = useState(false);
  const [dias, setDias] = useState([]);
  const futuros = range(esc.inicio, esc.fim).filter((d) => d >= hoje());
  return (
    <Dialog open onOpenChange={onClose}><DialogContent data-testid="regerar-dialog">
      <DialogHeader><DialogTitle>Gerar novamente</DialogTitle></DialogHeader>
      <p className="text-sm">Isso vai refazer a escala do período. Deseja continuar?</p>
      <label className="flex items-center gap-2 text-sm"><Checkbox checked={so} onCheckedChange={(v) => setSo(!!v)} data-testid="regerar-so-dias" />Regerar só os dias selecionados (os demais e os ajustes manuais ficam como estão)</label>
      {so && <div className="flex max-h-48 flex-wrap gap-1 overflow-auto">{futuros.map((d) => <button key={d} type="button" onClick={() => setDias((x) => (x.includes(d) ? x.filter((y) => y !== d) : [...x, d]))} data-testid={`regerar-dia-${d}`}
        className={`rounded-full border px-2 py-0.5 text-xs ${dias.includes(d) ? "bg-primary text-primary-foreground" : ""}`}>{br(d).slice(0, 5)}</button>)}</div>}
      <p className="text-xs text-muted-foreground">Dias que já passaram não são alterados.</p>
      <div className="flex gap-2"><Button onClick={() => onOk(so ? dias : [])} disabled={so && !dias.length} data-testid="regerar-confirmar">Sim, gerar novamente</Button><Button variant="outline" onClick={onClose} data-testid="regerar-cancelar">Cancelar</Button></div>
    </DialogContent></Dialog>
  );
}

const CFG0 = () => ({ nome: "", inicio: inicioSemana(addDays(hoje(), 7)), fim: addDays(inicioSemana(addDays(hoje(), 7)), 6), local_ids: [], participantes: [], modo: "igualitario", pesos: {}, quantidades: {}, regras: [], excecoes: [], montagem: "automatica" });

export default function Montar() {
  const [locais, setLocais] = useState([]);
  const [cors, setCors] = useState([]);
  const [fora, setFora] = useState([]);
  const [cfg, setCfg] = useState(CFG0());
  const [esc, setEsc] = useState(null);
  const [lista, setLista] = useState([]);
  const [modelos, setModelos] = useState([]);
  const [aj, setAj] = useState(null);
  const [extra, setExtra] = useState({ data: "", local_id: "", periodo_id: "" });
  const { can, user } = useAuth();
  const [nome, setNome] = useState("");
  const [sujo, setSujo] = useState(false);
  const [regerar, setRegerar] = useState(false);
  const [vista, setVista] = useState("lista");
  const [val, setVal] = useState(null);
  const [hl, setHl] = useState(null);
  const setEscV = (e) => { setEsc(e); setVal(null); };
  const [vagaPid, setVagaPid] = useState(null);
  const [produto, setProduto] = useState(new URLSearchParams(window.location.search).get("produto") || "");
  const [paramsNovo, setParamsNovo] = useState(null);
  useEffect(() => { if (!cfg.local_ids.length) return setParamsNovo(null); api.get("/escala/parametros", { params: { local_ids: cfg.local_ids.join(",") } }).then((r) => setParamsNovo(r.data)).catch(() => setParamsNovo(null)); return undefined; }, [cfg.local_ids.join(",")]); // eslint-disable-line
  useEffect(() => {  // aberto a partir do produto/local: produto e local já selecionados
    const q = new URLSearchParams(window.location.search);
    if (!locais.length || esc || (!q.get("produto") && !q.get("local"))) return;
    const lc = locais.find((l) => l.id === q.get("local"));
    const pid = q.get("produto") || lc?.empreendimento_id || "";
    setProduto(pid);
    const ls = locais.filter((l) => l.empreendimento_id === pid).sort((a, b) => (Number(a.prioridade) || 99) - (Number(b.prioridade) || 99));
    setCfg((x) => ({ ...x, local_ids: lc ? [lc.id] : ls.length ? [ls[0].id] : [] }));
  }, [locais.length]); // eslint-disable-line
  const vq = new URLSearchParams(window.location.search);
  useEffect(() => {  // link "Preencher vaga" do aviso: abre a vaga na escala aberta (cópia de trabalho, se publicada)
    if (!esc?.plantoes || !vq.get("vdata")) return;
    const p = esc.plantoes.find((x) => x.data === vq.get("vdata") && x.local_id === vq.get("vlocal") && x.periodo_id === vq.get("vper") && !x.corretor_id);
    if (p && ["rascunho", "alteracao"].includes(esc.status)) { setVista("manual"); setVagaPid(p.id); window.history.replaceState(null, "", "/escala?aba=montar"); }
  }, [esc?.id, esc?.status]); // eslint-disable-line
  const acaoValidar = async (x) => {
    if (x.tipo === "vaga_aberta" && x.plantao_id) return setVagaPid(x.plantao_id);
    if (x.acao?.tipo === "inverter") { try { setEscV((await api.post(`/escalas/${esc.id}/inverter`, { data: x.acao.data, local_id: x.acao.local_id })).data); toast.success("Manhã/tarde invertidos"); } catch (e) { erroEscala(e); } }
  };
  useEffect(() => { const q = new URLSearchParams(window.location.search); if (esc?.id) setVista(esc.montagem === "manual" || q.get("vdata") || q.get("vista") === "manual" ? "manual" : "lista"); setVal(null); }, [esc?.id]); // eslint-disable-line
  const validar = async () => { try { const { data } = await api.get(`/escalas/${esc.id}/validar`); setVal(data); if (!data.erros.length && !data.alertas.length) toast.success("Escala validada: nenhum erro ou alerta"); } catch (e) { erroEscala(e); } };
  const irPara = (x) => { if (!x.data) return; setVista("manual"); setHl(`${x.data}|${x.local_id}|${x.periodo_id}`); setTimeout(() => document.querySelector(`[data-testid="gm-cel-${x.data}|${x.local_id}|${x.periodo_id}"]`)?.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" }), 80); };
  const criarManual = async () => {
    try { const e = (await api.post("/escalas/manual", { nome: cfg.nome, inicio: cfg.inicio, fim: cfg.fim, local_ids: cfg.local_ids, participantes: cfg.participantes })).data; setEsc(e); setNome(e.nome); setSujo(false); setCfg(doEsc(e)); loadAux(); toast.success(`Escala criada para montagem manual: ${e.plantoes.length} vaga(s)`); }
    catch (e) { const d = e.response?.data?.detail; if (d?.code === "escala_sobreposta") { if (window.confirm(`${d.message}\n\nAbrir escala existente?`)) abrir(d.escala_id); } else erroEscala(e); }
  };
  const editando = esc && ["rascunho", "alteracao"].includes(esc.status);
  const [indisps, setIndisps] = useState([]);
  const loadIndisps = () => api.get("/escala/restricoes").then((r) => setIndisps(r.data)).catch(() => {});
  useEffect(() => { loadIndisps(); }, []);
  const loadAux = () => { api.get("/escalas-salvas").then((r) => setLista(r.data)); api.get("/escala/modelos").then((r) => setModelos(r.data)).catch(() => setModelos([])); };
  useEffect(() => { api.get("/plantao-locais").then((r) => setLocais(r.data.filter((x) => x.ativo))); api.get("/escala/corretores", { params: { fora: true } }).then((r) => { setCors(r.data.filter((c) => !c.motivo_fora)); setFora(r.data.filter((c) => c.motivo_fora)); }); loadAux(); }, []);
  const s = (k) => (v) => setCfg((x) => ({ ...x, [k]: v }));
  const abrir = async (x) => {
    try {
      const id = typeof x === "string" ? x : x.id;
      const st = typeof x === "string" ? (lista.find((l) => l.id === id) || {}).status : x.status;
      const e = st === "publicada" ? (await api.post(`/escalas/${id}/editar`)).data : (await api.get(`/escalas/${id}`)).data;
      setEsc(e); setNome(e.nome); setSujo(false); setCfg(doEsc(e)); loadAux();
    } catch (e) { erroEscala(e); }
  };
  const recarregar = async () => { if (esc) { const e = (await api.get(`/escalas/${esc.id}`)).data; setEscV(e); loadAux(); } };
  useEffect(() => { const id = new URLSearchParams(window.location.search).get("editar"); if (id) abrir({ id, status: new URLSearchParams(window.location.search).get("st") || "rascunho" }); }, []); // eslint-disable-line
  const salvarNome = async () => { if (!esc) return; try { const { data } = await api.put(`/escalas/${esc.id}/config`, { ...cfg, nome }); setNome(data.nome); setSujo(false); setEsc(data); setCfg(doEsc(data)); loadAux(); if (data.removidas) toast.info(`${data.removidas} vaga(s) fora do novo período/locais removidas`); toast.success(`${esc.status === "rascunho" ? "Rascunho salvo" : "Alterações salvas"} às ${new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`); } catch (e) { erroEscala(e); } };
  useEffect(() => { if (!sujo) return undefined; const t = setTimeout(salvarNome, 60000); const u = (ev) => { ev.preventDefault(); ev.returnValue = "Deseja salvar antes de sair?"; }; window.addEventListener("beforeunload", u); return () => { clearTimeout(t); window.removeEventListener("beforeunload", u); }; }, [sujo, nome]); // eslint-disable-line
  const aplicar = async (confirmar = false, motivo = "") => {
    try { const { data } = await api.post(`/escalas/${esc.id}/aplicar`, { confirmar, motivo }); toast.success(`Escala publicada atualizada: ${data.alteracoes} alteração(ões), ${data.avisados} corretor(es) avisado(s)`); setEsc(null); setCfg(CFG0()); loadAux(); }
    catch (e) {
      const d = e.response?.data?.detail;
      if (d?.code === "confirmar_publicacao" && window.confirm(`Alertas:\n• ${d.alertas.join("\n• ")}\n\nAtualizar a escala publicada mesmo assim?`)) return aplicar(true, motivo);
      if (d?.code === "publicacao_bloqueada") return window.alert(`Bloqueado — resolva antes:\n• ${d.bloqueios.join("\n• ")}`);
      if (e.response?.status === 400 && /motivo/i.test(errMsg(e))) { const m = window.prompt("Correção de dias que já passaram — informe o motivo"); if (m) return aplicar(confirmar, m); return undefined; }
      if (d?.code !== "confirmar_publicacao") erroEscala(e);
    }
    return undefined;
  };
  const descartar = async () => { if (!window.confirm("Descartar as alterações pendentes e voltar à escala como estava publicada?")) return; try { await api.post(`/escalas/${esc.id}/descartar`); toast.success("Alterações descartadas"); setEsc(null); setCfg(CFG0()); loadAux(); } catch (e) { erroEscala(e); } };
  const gerar = async (dias = []) => {
    setRegerar(false);
    try { const e = (await api.post("/escalas/gerar", { ...cfg, nome: editando ? nome : cfg.nome, dias, escala_id: editando ? esc.id : null })).data; setEsc(e); setNome(e.nome); setSujo(false); setCfg(doEsc(e)); loadAux(); toast.success(`${e.status === "alteracao" ? "Alterações pendentes salvas" : "Rascunho salvo"}: ${e.plantoes.length} vagas, ${e.vagas_abertas} sem corretor`); }
    catch (e) { const d = e.response?.data?.detail; if (d?.code === "escala_sobreposta") { if (window.confirm(`${d.message}\n\nAbrir escala existente?`)) abrir(d.escala_id); } else erroEscala(e); }
  };
  const publicar = () => publicarEscala(esc.id, () => { recarregar(); loadAux(); });
  const [exc, setExc] = useState(null);
  const escBase = esc && (esc.status === "alteracao" ? { ...esc, id: esc.origem_id, status: "publicada" } : esc);
  const salvarModelo = async () => { const nome = window.prompt("Nome do modelo de regras"); if (!nome) return; await api.post("/escala/modelos", { ...cfg, nome }); toast.success("Modelo salvo"); loadAux(); };
  const usarModelo = (id) => { const m = modelos.find((x) => x.id === id); if (m) setCfg((x) => ({ ...x, ...Object.fromEntries(Object.entries(m.config).filter(([, v]) => v != null)) })); };
  const mover = async (a, b) => { try { await api.post(`/plantoes/${a}/trocar-com/${b}`); recarregar(); } catch (e) { erroEscala(e); } };
  const incluir = async () => { try { await comConfirmacao((x) => api.post("/plantoes", { escala_id: esc.id, ...extra, ...x })); toast.success("Vaga incluída"); recarregar(); } catch (e) { erroEscala(e); } };
  const lx = locais.find((x) => x.id === extra.local_id);
  const [pend, loadPend] = usePendentes(true);
  return (
    <div className={`grid items-start gap-5 ${esc && vista === "manual" ? "" : "xl:grid-cols-[minmax(0,1fr)_380px]"}`}>
    <div className="min-w-0 space-y-5" data-testid="montar-escala">
      <PendentesBanner lista={pend} onAplicado={() => { loadPend(); if (esc?.status === "alteracao") { setEsc(null); setCfg(CFG0()); } loadAux(); }} />
      <Card className="flex flex-wrap items-end gap-3 p-4">
        <Button variant="outline" onClick={() => { setEsc(null); setCfg(CFG0()); setNome(""); }} data-testid="montar-nova"><Plus className="mr-1 h-4 w-4" />Nova escala</Button>
        <NativeSelect label="Aplicar modelo" value="" onChange={usarModelo} options={modelos.map((m) => ({ value: m.id, label: m.nome }))} testid="montar-modelo" className="w-56" />
        <Button variant="outline" onClick={salvarModelo} data-testid="montar-salvar-modelo"><Save className="mr-1 h-4 w-4" />Salvar como modelo</Button>
      </Card>
      {editando && <div className="rounded-lg border-l-4 border-amber-500 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900" data-testid="montar-editando">Editando: {esc.nome} – {SIT[esc.status]}</div>}
      {(!esc || editando) && (
        <Card className="space-y-4">
          {editando && <ParametrosUsados p={esc.parametros} />}
          <div className="grid gap-3 sm:grid-cols-4">
            {!editando && <TextField label="Nome (opcional)" value={cfg.nome} onChange={s("nome")} testid="montar-nome" />}
            <DateField label="Data inicial" value={cfg.inicio} onChange={(v) => { s("inicio")(v); setSujo(!!esc); }} testid="montar-inicio" />
            <DateField label="Data final" value={cfg.fim} onChange={(v) => { s("fim")(v); setSujo(!!esc); }} testid="montar-fim" />
            {!editando && <NativeSelect label="Montagem" value={cfg.montagem} onChange={s("montagem")} options={[{ value: "automatica", label: "Automática" }, { value: "manual", label: "Manual (arrastar corretores)" }]} testid="montar-montagem" placeholder="" />}
            <NativeSelect label="Distribuição" value={cfg.modo} onChange={s("modo")} options={[{ value: "igualitario", label: "Igualitário" }, { value: "personalizado", label: "Personalizado (peso/quantidade)" }]} testid="montar-modo" placeholder="" />
          </div>
          <ProdutoLocal locais={locais} produto={produto} setProduto={setProduto} localIds={cfg.local_ids} setLocalIds={(v) => { s("local_ids")(v); setSujo(!!esc); }} />
          {!editando && cfg.local_ids.length > 0 && <ParametrosUsados p={paramsNovo && { ...paramsNovo, previa: true }} />}
          <div className="space-y-2">
            <div className="flex items-center justify-between"><p className="text-xs font-semibold uppercase text-muted-foreground">Participantes (nenhum marcado = todos)</p>
              <Button size="sm" variant="ghost" onClick={() => s("participantes")(cfg.participantes.length === cors.length ? [] : cors.map((c) => c.id))} data-testid="montar-todos">{cfg.participantes.length === cors.length ? "Desmarcar todos" : "Marcar todos"}</Button></div>
            {cors.map((c) => <Participante key={c.id} c={c} cfg={cfg} setCfg={setCfg} locais={locais} indisps={indisps} onIndisp={loadIndisps} pls={esc?.plantoes || []}
              escopo={{ escala_id: esc?.id, local_ids: cfg.local_ids, onRetirado: recarregar }} />)}
            {!cors.length && <p className="text-sm text-muted-foreground">Nenhum corretor ativo.</p>}
            {fora.map((c) => (
              <div key={c.id} className="rounded-lg border border-dashed bg-muted/40 p-3 opacity-70" data-testid={`part-fora-${c.id}`}>
                <b className="text-sm text-muted-foreground">{c.name}</b>
                <p className="text-xs text-muted-foreground" data-testid={`part-fora-motivo-${c.id}`}>Fora da escala: {c.motivo_fora}</p>
              </div>
            ))}
          </div>
          {editando ? <div className="flex flex-wrap gap-2">
            <Button onClick={salvarNome} data-testid="montar-salvar-parametros"><Save className="mr-1 h-4 w-4" />Salvar alterações (sem regerar)</Button>
            <Button variant="outline" onClick={() => setRegerar(true)} data-testid="montar-gerar-novamente"><Wand2 className="mr-1 h-4 w-4" />Gerar novamente</Button>
          </div> : null}
          {cfg.montagem !== "manual" && can("escala.gerenciar") && <div className="flex flex-wrap gap-2"><DiagnosticoGeracao cfg={cfg} escalaId={editando ? esc?.id : null} /></div>}
          {editando ? null : cfg.montagem === "manual" ? <Button onClick={criarManual} disabled={!cfg.local_ids.length} data-testid="montar-criar-manual"><Plus className="mr-1 h-4 w-4" />Criar escala para montar manualmente</Button> : <Button onClick={() => gerar()} disabled={!cfg.local_ids.length} data-testid="montar-gerar"><Wand2 className="mr-1 h-4 w-4" />Gerar escala</Button>}
        </Card>
      )}
      {esc && (
        <Card className="space-y-3" data-testid="montar-resultado">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-[260px] flex-1 space-y-1">
              <div className="flex items-end gap-2"><TextField label="Nome da escala" value={nome} onChange={(v) => { setNome(v); setSujo(true); }} testid="montar-nome-escala" className="w-full max-w-md" />
                <Button onClick={salvarNome} data-testid="montar-salvar-escala"><Save className="mr-1 h-4 w-4" />SALVAR ESCALA</Button></div>
              <p className="text-xs text-muted-foreground" data-testid="montar-salvo-em">{sujo ? "Alterações não salvas" : `${esc.status === "rascunho" ? "Rascunho" : "Alterações pendentes"} salvo às ${new Date(esc.updated_at || Date.now()).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`} · {esc.status === "alteracao" ? "Escala PUBLICADA em edição: as mudanças só valem depois de \"Salvar e atualizar\"" : "Rascunho — não aparece na Escala Geral nem para os corretores; arraste um nome para mover/trocar, clique para trocar"}</p></div>
            <div className="flex gap-2">
              <span className={`rounded-full px-3 py-1 text-xs font-bold ${esc.vagas_abertas ? "bg-red-100 text-red-700" : "bg-emerald-100 text-emerald-800"}`} data-testid="montar-vagas-abertas">{esc.vagas_abertas} vaga(s) sem corretor</span>
              {esc.status === "alteracao" && <>
                {["ADMIN", "GERENTE_ADM"].includes(user.role) && <Button onClick={() => aplicar(false)} data-testid="montar-aplicar"><Send className="mr-1 h-4 w-4" />SALVAR E ATUALIZAR A ESCALA PUBLICADA</Button>}
                <Button variant="outline" onClick={descartar} data-testid="montar-descartar">DESCARTAR ALTERAÇÕES</Button>
                {!["ADMIN", "GERENTE_ADM"].includes(user.role) && <span className="text-xs text-amber-700" data-testid="montar-pendente-aviso">Alterações pendentes: o Gerente Administrativo aplica na escala publicada.</span>}
              </>}
              {podeExcluir(can, user, escBase) && <Button variant="outline" className="border-red-300 text-red-700" onClick={() => setExc(escBase.id)} data-testid="montar-excluir"><Trash2 className="mr-1 h-4 w-4" />EXCLUIR ESCALA</Button>}
              {exc && <ExcluirEscala id={exc} onClose={() => setExc(null)} onDone={(d) => { if (d.modo === "inteira") { setEsc(null); setCfg(CFG0()); } else recarregar(); loadAux(); }} />}
              {esc.status === "rascunho" && <>{can("escala.gerenciar") && <Button onClick={publicar} data-testid="montar-publicar"><Send className="mr-1 h-4 w-4" />Publicar</Button>}</>}
            </div>
          </div>
          {esc.avisos?.length > 0 && <div className="rounded-lg bg-amber-50 p-3 text-xs text-amber-900" data-testid="montar-avisos">{esc.avisos.filter((a) => !["regra_quebrada", "vaga_aberta"].includes(a.tipo)).map((a, i) => <p key={i} className={a.tipo === "resumo" ? "font-semibold" : ""} data-testid={`montar-aviso-${a.tipo}`}>{a.tipo === "excecao_regra" || a.tipo === "preferencia" || a.tipo === "falta" ? "⚠ " : ""}{a.tipo === "todos" ? <span className="mr-1 rounded bg-primary px-1 text-[10px] font-bold text-primary-foreground">TODOS</span> : null}{a.tipo === "todos" ? a.mensagem.replace(/^TODOS — /, "") : a.mensagem}</p>)}</div>}
          <Conformidade itens={esc.conformidade} />
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-full border p-0.5 text-xs" data-testid="montar-vista">
              {[["manual", "Grade manual (dias × turnos)"], ["lista", "Visualização por dia"]].map(([v, l]) => <button key={v} type="button" onClick={() => setVista(v)} className={`rounded-full px-3 py-1 transition-colors ${vista === v ? "bg-primary text-primary-foreground" : ""}`} data-testid={`montar-vista-${v}`}>{l}</button>)}
            </div>
            <Button onClick={validar} variant={val && !val.erros.length ? "outline" : "default"} data-testid="montar-validar"><CheckCircle2 className="mr-1 h-4 w-4" />VALIDAR</Button>
            {!val && <span className="text-xs text-muted-foreground" data-testid="montar-validar-dica">Ao publicar, a validação roda de novo: erros bloqueiam, alertas pedem confirmação.</span>}
          </div>
          <ResumoGeracao esc={esc} onPreencher={setVagaPid} />
          {vagaPid && <PreencherVaga pid={vagaPid} onClose={() => setVagaPid(null)} onDone={recarregar} />}
          <ValidacaoPainel v={val} onIr={irPara} onAcao={acaoValidar} />
          <TurnoStats plantoes={esc.plantoes} />
          {vista === "manual" ? <GradeManual esc={esc} locais={locais} cors={cors} fora={fora} setEsc={setEscV} hl={hl} onPreencher={setVagaPid} />
            : <Grade plantoes={esc.plantoes} exclusoes={esc.exclusoes} dias={range(esc.inicio, esc.fim)} gerenciar onDrop={mover} onCell={setAj} />}
          <div className="flex flex-wrap items-end gap-2 border-t pt-3">
            <DateField label="Incluir vaga em" value={extra.data} onChange={(v) => setExtra({ ...extra, data: v })} testid="extra-data" className="w-40" />
            <NativeSelect label="Local" value={extra.local_id} onChange={(v) => setExtra({ ...extra, local_id: v, periodo_id: "" })} options={locais.filter((l) => esc.local_ids.includes(l.id)).map((l) => ({ value: l.id, label: l.nome }))} testid="extra-local" className="w-48" />
            {lx && <NativeSelect label="Período" value={extra.periodo_id} onChange={(v) => setExtra({ ...extra, periodo_id: v })} options={lx.periodos.map((p) => ({ value: p.id, label: p.nome }))} testid="extra-periodo" className="w-32" />}
            <Button variant="outline" onClick={incluir} disabled={!extra.data || !extra.periodo_id} data-testid="extra-incluir"><Plus className="mr-1 h-4 w-4" />Incluir</Button>
          </div>
        </Card>
      )}
      {regerar && <Regerar esc={esc} onClose={() => setRegerar(false)} onOk={gerar} />}
      {aj && <AjustePlantao p={aj} cors={cors} onClose={() => setAj(null)} onDone={() => { setAj(null); recarregar(); }} />}
    </div>
    <EscalasSalvas lista={lista} locais={locais} atual={esc?.origem_id || esc?.id} onAbrir={abrir} onReload={(rem) => { if (rem && esc?.id === rem) { setEsc(null); setCfg(CFG0()); } loadAux(); }} onVerGeral={(e) => { window.location.href = `/escala?aba=geral&data=${e.inicio}`; }} />
    </div>
  );
}
