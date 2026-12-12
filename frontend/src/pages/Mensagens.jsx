import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Send, Eye, MessageCircle, History, Plus, Trash2, Camera } from "lucide-react";
import { api, errMsg, fileUrl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Field, Empty } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const AG = [["aniversario", "Aniversário (automático)"], ["datas", "Datas marcadas no calendário"], ["dia_mes", "Dia do mês"], ["dia_semana", "Dia da semana"], ["unica", "Única / enviar agora"]];
const SEM = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
const PERFIS = ["CORRETOR", "SDR", "SUPERVISOR", "GERENTE"];
const TIPOS_CLI = [["promocional", "Promocional"], ["aniversario", "Aniversário"], ["natal", "Natal"], ["ano_novo", "Ano Novo"]];
const VARS = { equipe: "{NOME} {PRIMEIRO_NOME} {DATA} {EQUIPE}", clientes: "{NOME_CLIENTE} {PRIMEIRO_NOME} {NOME_CORRETOR} {TELEFONE_CORRETOR} {LOTEAMENTO} {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO}" };
const NOVA = (publico) => ({ publico, titulo: "", texto: "", fotos: [], link: "", tipo_cliente: "promocional", destinatarios: { modo: "todos" }, agendamento: { tipo: "unica" }, horario: "09:00", vigencia_ini: "", vigencia_fim: "", status: "ativa", canais: { app: true, email: true, whatsapp: true } });
const agTxt = (m) => {
  const a = m.agendamento || {};
  return { aniversario: "Aniversário", datas: `Datas: ${(a.datas || []).join(", ")}`, dia_mes: `Todo dia ${(a.dias_mes || []).join(", ")}`, dia_semana: `Toda ${(a.dias_semana || []).map((d) => SEM[d]).join(", ")}`, unica: a.agora ? "Enviar agora" : `Única: ${a.data || ""}` }[a.tipo];
};

function Editor({ m, setM, opcoes, comemorativas }) {
  const a = m.agendamento || {};
  const sa = (k, v) => setM({ ...m, agendamento: { ...a, [k]: v } });
  const d = m.destinatarios || {};
  const sd = (k, v) => setM({ ...m, destinatarios: { ...d, [k]: v } });
  const toggle = (arr, v) => (arr || []).includes(v) ? arr.filter((x) => x !== v) : [...(arr || []), v];
  const [novaData, setNovaData] = useState("");
  const [sel, setSel] = useState({ loteamentos: [], corretores: [] });
  useEffect(() => {
    if (m.publico !== "clientes") return;
    api.get("/loteamentos").then((r) => setSel((o) => ({ ...o, loteamentos: r.data.map((l) => ({ value: l.id, label: l.nome })) }))).catch(() => {});
    api.get("/users/options").then((r) => setSel((o) => ({ ...o, corretores: r.data.map((u) => ({ value: u.id, label: u.name })) }))).catch(() => {});
  }, [m.publico]);
  const foto = async (file) => {
    const fd = new FormData(); fd.append("file", file);
    try { const { data } = await api.post("/mensagens/fotos", fd); setM({ ...m, fotos: [...m.fotos, data.id] }); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="grid max-h-[70vh] gap-3 overflow-y-auto pr-1 sm:grid-cols-2">
      {m.publico === "clientes" && <NativeSelect label="Tipo" value={m.tipo_cliente} onChange={(v) => setM({ ...m, tipo_cliente: v })} options={[...TIPOS_CLI, ...comemorativas.map((c) => [c, c])].map(([value, label]) => ({ value, label }))} testid="msg-tipo" />}
      <TextField label="Título" value={m.titulo} onChange={(v) => setM({ ...m, titulo: v })} testid="msg-titulo" className="sm:col-span-2" />
      <Field label={`Texto — variáveis: ${VARS[m.publico]}`} className="sm:col-span-2"><textarea className="min-h-24 w-full rounded-md border p-2 text-sm" value={m.texto} onChange={(e) => setM({ ...m, texto: e.target.value })} data-testid="msg-texto" /></Field>
      <Field label="Fotos" className="sm:col-span-2">
        <div className="flex flex-wrap items-center gap-2">
          {m.fotos.map((f) => <div key={f} className="relative"><img src={`${process.env.REACT_APP_BACKEND_URL}/api/public/msg-foto/${f}`} alt="" className="h-16 w-16 rounded object-cover" /><button type="button" className="absolute -right-1 -top-1 rounded-full bg-red-600 px-1 text-[10px] text-white" onClick={() => setM({ ...m, fotos: m.fotos.filter((x) => x !== f) })}>×</button></div>)}
          <label title="Adicionar foto" aria-label="Adicionar foto" className="flex h-16 w-16 cursor-pointer items-center justify-center rounded border border-dashed hover:bg-secondary" data-testid="msg-foto-btn"><Camera className="h-5 w-5" /><input type="file" accept="image/*" className="hidden" onChange={(e) => e.target.files[0] && foto(e.target.files[0])} data-testid="msg-foto-input" /></label>
        </div>
      </Field>
      {m.publico === "clientes" && <TextField label="Link opcional (página do empreendimento/imóvel)" value={m.link} onChange={(v) => setM({ ...m, link: v })} testid="msg-link" className="sm:col-span-2" />}
      <NativeSelect label="Destinatários" value={d.modo} onChange={(v) => sd("modo", v)} options={[{ value: "todos", label: m.publico === "equipe" ? "Todos os corretores" : "Todos os clientes" }, { value: "especificos", label: "Específicos" }, { value: "filtro", label: m.publico === "equipe" ? "Por perfil / equipe" : "Por filtros" }]} testid="msg-dest-modo" />
      {d.modo === "especificos" && (
        <Field label="Selecione" className="sm:col-span-2"><div className="flex max-h-32 flex-wrap gap-1 overflow-y-auto" data-testid="msg-dest-ids">{opcoes.map((o) => <button key={o.id} type="button" onClick={() => sd("ids", toggle(d.ids, o.id))} className={`rounded-full border px-2 py-0.5 text-xs ${(d.ids || []).includes(o.id) ? "bg-primary text-white" : ""}`}>{o.nome}</button>)}</div></Field>
      )}
      {d.modo === "filtro" && m.publico === "equipe" && (
        <Field label="Perfis"><div className="flex flex-wrap gap-1" data-testid="msg-dest-perfis">{PERFIS.map((p) => <button key={p} type="button" onClick={() => sd("perfis", toggle(d.perfis, p))} className={`rounded-full border px-2 py-0.5 text-xs ${(d.perfis || []).includes(p) ? "bg-primary text-white" : ""}`}>{p}</button>)}</div></Field>
      )}
      {d.modo === "filtro" && m.publico === "clientes" && ["produto", "situacao_crm", "corretor_id", "cidade", "motivo_encerramento", "loteamento_comprado"].map((k) => {
        const lb = { produto: "Produto de interesse", situacao_crm: "Situação no CRM", corretor_id: "Corretor responsável", cidade: "Cidade", motivo_encerramento: "Lead encerrado por motivo", loteamento_comprado: "Comprou loteamento" }[k];
        const set = (v) => sd("filtros", { ...(d.filtros || {}), [k]: v });
        const op = { produto: sel.loteamentos, loteamento_comprado: sel.loteamentos, corretor_id: sel.corretores }[k];
        return op ? <NativeSelect key={k} label={lb} value={(d.filtros || {})[k] || ""} onChange={set} placeholder="Todos" options={op} testid={`msg-filtro-${k}`} />
          : <TextField key={k} label={lb} value={(d.filtros || {})[k] || ""} onChange={set} testid={`msg-filtro-${k}`} />;
      })}
      <NativeSelect label="Agendamento" value={a.tipo} onChange={(v) => setM({ ...m, agendamento: { tipo: v } })} options={AG.map(([value, label]) => ({ value, label }))} testid="msg-ag-tipo" />
      <TextField label="Horário" type="time" value={m.horario} onChange={(v) => setM({ ...m, horario: v })} testid="msg-horario" />
      {a.tipo === "aniversario" && m.publico === "equipe" && <label className="flex items-center gap-2 text-sm sm:col-span-2"><Switch checked={!!a.avisar_equipe} onCheckedChange={(v) => sa("avisar_equipe", v)} data-testid="msg-avisar-equipe" />Avisar também a equipe ("Hoje é aniversário de {"{NOME}"}")</label>}
      {a.tipo === "datas" && (
        <Field label="Datas marcadas" className="sm:col-span-2">
          <div className="flex flex-wrap items-center gap-2"><DateInput value={novaData} onChange={setNovaData} testid="msg-ag-data" />
            <Button size="sm" variant="outline" type="button" onClick={() => novaData && sa("datas", [...new Set([...(a.datas || []), novaData])])} data-testid="msg-ag-data-add">Adicionar</Button>
            {(a.datas || []).map((x) => <span key={x} className="rounded-full bg-secondary px-2 text-xs">{x.split("-").reverse().join("/")} <button type="button" onClick={() => sa("datas", a.datas.filter((y) => y !== x))}>×</button></span>)}</div>
        </Field>
      )}
      {a.tipo === "dia_mes" && <Field label="Dias do mês" className="sm:col-span-2"><div className="flex flex-wrap gap-1" data-testid="msg-ag-dias-mes">{Array.from({ length: 31 }, (_, i) => i + 1).map((n) => <button key={n} type="button" onClick={() => sa("dias_mes", toggle(a.dias_mes, n))} className={`w-8 rounded border text-xs ${(a.dias_mes || []).includes(n) ? "bg-primary text-white" : ""}`}>{n}</button>)}</div><p className="text-xs text-muted-foreground">Meses sem o dia (ex.: 31) enviam no último dia.</p></Field>}
      {a.tipo === "dia_semana" && <Field label="Dias da semana" className="sm:col-span-2"><div className="flex gap-1" data-testid="msg-ag-dias-semana">{SEM.map((s, i) => <button key={s} type="button" onClick={() => sa("dias_semana", toggle(a.dias_semana, i))} className={`rounded border px-2 text-xs ${(a.dias_semana || []).includes(i) ? "bg-primary text-white" : ""}`}>{s}</button>)}</div></Field>}
      {a.tipo === "unica" && (
        <div className="flex items-end gap-3 sm:col-span-2">
          {!a.agora && <Field label="Data do envio"><DateInput value={(a.data || "").slice(0, 10)} onChange={(v) => sa("data", `${v}T${(a.data || "").slice(11, 16) || "09:00"}`)} testid="msg-ag-unica" /></Field>}
          {!a.agora && <TextField label="Hora do envio" type="time" value={(a.data || "").slice(11, 16)} onChange={(v) => sa("data", `${(a.data || "").slice(0, 10)}T${v}`)} testid="msg-ag-unica-hora" />}
          <label className="flex items-center gap-2 pb-2 text-sm"><Switch checked={!!a.agora} onCheckedChange={(v) => sa("agora", v)} data-testid="msg-ag-agora" />Enviar agora</label>
        </div>
      )}
      <Field label="Vigência — início"><DateInput value={m.vigencia_ini} onChange={(v) => setM({ ...m, vigencia_ini: v })} testid="msg-vig-ini" /></Field>
      <Field label="Vigência — fim (opcional)"><DateInput value={m.vigencia_fim || ""} onChange={(v) => setM({ ...m, vigencia_fim: v })} testid="msg-vig-fim" /></Field>
      <div className="flex flex-wrap gap-4 text-sm sm:col-span-2">
        <label className="flex items-center gap-2"><Switch checked={m.status === "ativa"} onCheckedChange={(v) => setM({ ...m, status: v ? "ativa" : "pausada" })} data-testid="msg-status" />Ativa</label>
        {m.publico === "clientes" && <label className="flex items-center gap-2"><Switch checked={!!m.canais?.email} onCheckedChange={(v) => setM({ ...m, canais: { ...m.canais, email: v } })} data-testid="msg-canal-email" />E-mail</label>}
        <label className="flex items-center gap-2"><Switch checked={!!m.canais?.whatsapp} onCheckedChange={(v) => setM({ ...m, canais: { ...m.canais, whatsapp: v } })} data-testid="msg-canal-whatsapp" />Lista de envio WhatsApp</label>
      </div>
    </div>
  );
}

export default function Mensagens({ publico }) {
  const { can } = useAuth();
  const [sp] = useSearchParams();
  const [aba, setAba] = useState(sp.get("aba") || "mensagens");
  const [data, setData] = useState({ items: [], comemorativas: [] });
  const [edit, setEdit] = useState(null);
  const [prev, setPrev] = useState(null);
  const [hist, setHist] = useState(null);
  const [wa, setWa] = useState([]);
  const [aniv, setAniv] = useState([]);
  const [opcoes, setOpcoes] = useState([]);
  const load = () => api.get("/mensagens", { params: { publico } }).then((r) => setData(r.data));
  useEffect(() => {
    load();
    api.get("/mensagens-whatsapp", { params: { publico } }).then((r) => setWa(r.data)).catch(() => {});
    api.get("/mensagens-aniversariantes", { params: { publico } }).then((r) => setAniv(r.data)).catch(() => {});
    (publico === "equipe" ? api.get("/users/options").then((r) => r.data.map((u) => ({ id: u.id, nome: u.name }))) : api.get("/people", { params: { tipo: "cliente" } }).then((r) => r.data.map((p) => ({ id: p.id, nome: p.nome })))).then(setOpcoes).catch(() => {});
  }, [publico]); // eslint-disable-line react-hooks/exhaustive-deps
  const salvar = async () => {
    try {
      if (edit.id) await api.put(`/mensagens/${edit.id}`, edit); else await api.post("/mensagens", edit);
      toast.success("Mensagem salva"); setEdit(null); load();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const act = async (fn, ok) => { try { const { data: d } = await fn(); toast.success(ok(d)); load(); } catch (e) { toast.error(errMsg(e)); } };
  const titulo = publico === "equipe" ? "Mensagens para a Equipe" : "Mensagens para Clientes";
  return (
    <div data-testid={`mensagens-${publico}-page`}>
      <PageHead title={titulo} sub={publico === "equipe" ? "Mensagens automáticas aos corretores no app (sino) e por push." : "Promoções, aniversários e datas comemorativas por e-mail e lista de WhatsApp (só para quem aceitou receber)."}>
        <Button onClick={() => setEdit(NOVA(publico))} data-testid="msg-nova"><Plus className="mr-1 h-4 w-4" />Nova mensagem</Button>
      </PageHead>
      <div className="mb-4 flex gap-2">{[["mensagens", "Mensagens"], ["whatsapp", `Envio WhatsApp de hoje (${wa.length})`], ["aniversariantes", "Aniversariantes"]].map(([k, l]) => <Button key={k} size="sm" variant={aba === k ? "default" : "outline"} onClick={() => setAba(k)} data-testid={`msg-aba-${k}`}>{l}</Button>)}</div>
      {aba === "mensagens" && (data.items.length === 0 ? <Empty>Nenhuma mensagem.</Empty> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {data.items.map((m) => (
            <Card key={m.id} className="space-y-2" data-testid={`msg-card-${m.id}`}>
              <div className="flex items-start justify-between gap-2"><p className="font-bold">{m.titulo}</p><span className={`rounded-full px-2 text-[10px] font-semibold ${m.status === "ativa" ? "bg-emerald-100 text-emerald-800" : "bg-secondary"}`}>{m.modelo ? "Modelo · " : ""}{m.status}</span></div>
              <p className="line-clamp-3 text-sm text-muted-foreground">{m.texto}</p>
              <p className="text-xs">{agTxt(m)} · {m.horario}{m.ultimo_envio?.data ? ` · último envio ${m.ultimo_envio.data} (${m.ultimo_envio.qtd})` : ""}</p>
              {m.fotos?.length > 0 && <div className="flex gap-1">{m.fotos.map((f) => <img key={f} src={`${process.env.REACT_APP_BACKEND_URL}/api/public/msg-foto/${f}`} alt="" className="h-10 w-10 rounded object-cover" />)}</div>}
              <div className="flex flex-wrap gap-1">
                <Button size="sm" variant="outline" onClick={() => setEdit({ ...NOVA(publico), ...m })} data-testid={`msg-editar-${m.id}`}>Editar</Button>
                <Button size="sm" variant="outline" onClick={() => api.post("/mensagens/preview", { msg: { ...NOVA(publico), ...m } }).then((r) => setPrev(r.data))} data-testid={`msg-preview-${m.id}`}><Eye className="mr-1 h-3 w-3" />Pré-visualizar</Button>
                <Button size="sm" variant="outline" onClick={() => act(() => api.post(`/mensagens/${m.id}/teste`), () => "Teste enviado para você")} data-testid={`msg-teste-${m.id}`}><Send className="mr-1 h-3 w-3" />Enviar teste para mim</Button>
                <Button size="sm" variant="outline" onClick={() => (m.publico !== "clientes" || !(m.canais || {}).email || window.confirm(`Enviar agora "${m.titulo}"? Os clientes desta mensagem recebem o e-mail na hora.`)) && act(() => api.post(`/mensagens/${m.id}/enviar-agora`), (d) => `${d.enviados} envio(s) gerado(s)`)} data-testid={`msg-agora-${m.id}`}>Enviar agora</Button>
                <Button size="sm" variant="ghost" onClick={() => api.get(`/mensagens/${m.id}/historico`).then((r) => setHist(r.data))} data-testid={`msg-hist-${m.id}`}><History className="mr-1 h-3 w-3" />Histórico</Button>
                {!m.modelo && <Button size="sm" variant="ghost" onClick={() => act(() => api.delete(`/mensagens/${m.id}`), () => "Excluída")} data-testid={`msg-excluir-${m.id}`}><Trash2 className="h-3 w-3" /></Button>}
              </div>
            </Card>
          ))}
        </div>
      ))}
      {aba === "whatsapp" && (wa.length === 0 ? <Empty>Nenhum envio de WhatsApp gerado hoje.</Empty> : (
        <Card className="divide-y p-0" data-testid="msg-whatsapp-lista">
          {wa.map((e) => (
            <div key={e.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
              <div className="min-w-0"><p className="font-semibold">{e.destinatario} <span className="text-xs font-normal text-muted-foreground">· {e.titulo} · {e.status}</span></p><p className="line-clamp-2 text-xs text-muted-foreground">{e.texto}</p></div>
              <Button size="sm" asChild onClick={() => api.post(`/mensagens-whatsapp/${e.id}/enviado`)} data-testid={`msg-wa-abrir-${e.id}`}><a href={e.whatsapp_url} target="_blank" rel="noreferrer"><MessageCircle className="mr-1 h-3 w-3" />Abrir conversa</a></Button>
            </div>
          ))}
        </Card>
      ))}
      {aba === "aniversariantes" && (
        <Card className="divide-y p-0" data-testid="msg-aniversariantes">
          {aniv.map((x) => <div key={x.id} className="flex justify-between p-2 text-sm"><span>{x.nome}{x.perfil ? ` · ${x.perfil}` : ""}</span><span className={x.sem_data ? "text-amber-700" : ""}>{x.sem_data ? "Sem data de nascimento — não recebe" : x.nascimento.split("-").reverse().join("/")}{publico === "clientes" && !x.aceita ? " · não aceita mensagens" : ""}</span></div>)}
        </Card>
      )}
      <Dialog open={!!edit} onOpenChange={() => setEdit(null)}>
        <DialogContent className="max-w-3xl" data-testid="msg-editor">
          <DialogHeader><DialogTitle>{edit?.id ? "Editar mensagem" : "Nova mensagem"}</DialogTitle></DialogHeader>
          {edit && <Editor m={edit} setM={setEdit} opcoes={opcoes} comemorativas={data.comemorativas} />}
          <DialogFooter><Button onClick={salvar} data-testid="msg-salvar">Salvar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!prev} onOpenChange={() => setPrev(null)}>
        <DialogContent data-testid="msg-preview">
          <DialogHeader><DialogTitle>{prev?.titulo}</DialogTitle></DialogHeader>
          <p className="whitespace-pre-wrap text-sm">{prev?.texto}</p>
          {prev?.fotos?.map((f) => <img key={f} src={`${process.env.REACT_APP_BACKEND_URL}${f}`} alt="" className="max-h-64 rounded" />)}
        </DialogContent>
      </Dialog>
      <Dialog open={!!hist} onOpenChange={() => setHist(null)}>
        <DialogContent className="max-w-3xl" data-testid="msg-historico">
          <DialogHeader><DialogTitle>Histórico de envios</DialogTitle></DialogHeader>
          <div className="max-h-[60vh] overflow-y-auto text-sm">
            {(hist || []).length === 0 ? <p>Nenhum envio ainda.</p> : hist.map((e) => <p key={e.id} className="border-b py-1">{new Date(e.enviado_em).toLocaleString("pt-BR")} · {e.destinatario} · {e.canal} · {e.status}{e.canal === "app" ? (e.lida ? " · lida" : " · não lida") : ""}{e.teste ? " · teste" : ""}</p>)}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
