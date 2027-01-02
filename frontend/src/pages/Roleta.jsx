import { LigarEscala, StatusEscala } from "@/components/LigarEscala";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, X, GripVertical, Shuffle, UserMinus, UserCheck } from "lucide-react";
import { api, errMsg, fileUrl, fmtDateTime } from "@/lib/api";
import { PageHead, Card, Empty, NativeSelect, TextField, Field } from "@/components/Kit";
import { useProdutos } from "@/components/CadastroCorretor";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Checkbox } from "@/components/ui/checkbox";
import { useAuth } from "@/context/Auth";
import { PainelPlantao } from "@/components/RoletaPlantao";
import { RoletaOrdem } from "@/components/RoletaOrdem";
const vinculada = (d) => { const v = d?.escala?.verificacao; if (d?.escala?.ativo && v?.ok) toast.info(`${v.mensagem}${v.aviso_inicio ? `. ${v.aviso_inicio}` : ""}`, { duration: 8000 }); };

const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
const NOVA = { forma: "sequencial", tipo: "normal", locais: [], confirmacao_reenvio_min: 30, nome: "", produto_id: "", membros: [], qtd_padrao: 1, prazo_aceite_min: 15, repassar_expirado: true, dias: [1, 2, 3, 4, 5, 6], hora_ini: "08:00", hora_fim: "20:00", h24: false, status: "ativa", fora_horario: "fila", perde_vez: true };

const Avatar = ({ u }) => (u.photo_id ? <img src={fileUrl(u.photo_id)} alt="" className="h-8 w-8 rounded-full object-cover" />
  : <span className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/15 text-xs font-bold text-primary">{(u.name || u.nome || "?").split(" ").map((x) => x[0]).slice(0, 2).join("")}</span>);

function Disponivel({ u, onAdd, disabled }) {
  return (
    <div draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", `add:${u.id}`)} data-testid={`roleta-disp-${u.id}`}
      className={`flex cursor-grab items-center gap-2 rounded-xl border bg-card p-2 transition-transform hover:-translate-y-0.5 ${disabled ? "border-dashed opacity-60" : ""}`}>
      <Avatar u={u} />
      <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{u.name}</p>
        <p className="text-[11px] text-muted-foreground">{disabled ? "não atende este produto" : u.produto?.modo === "focado" ? "Focado" : "Todos"}</p></div>
      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => onAdd(u.id)} data-testid={`roleta-add-${u.id}`}>Adicionar à roleta</Button>
    </div>
  );
}

function Editor({ inicial, onSaved }) {
  const produtos = useProdutos();
  const [r, setR] = useState(inicial);
  const [cors, setCors] = useState([]);
  const [outro, setOutro] = useState(![1, 2].includes(inicial.qtd_padrao));
  const [locais, setLocais] = useState([]);
  const plantao = r.tipo === "plantao";
  useEffect(() => { setR(inicial); setOutro(![1, 2].includes(inicial.qtd_padrao)); }, [inicial]);
  useEffect(() => { plantao && api.get("/leads/plantao-hoje").then((x) => setLocais(x.data.locais || [])).catch(() => {}); }, [plantao]);
  useEffect(() => { !plantao && r.produto_id && api.get("/roletas-corretores", { params: { produto_id: r.produto_id } }).then((x) => setCors(x.data)); }, [r.produto_id, plantao]);
  const s = (k) => (v) => setR((x) => ({ ...x, [k]: v }));
  const ids = r.membros.map((m) => m.user_id);
  const livres = cors.filter((c) => !ids.includes(c.id));
  const add = (uid, antes = null) => {
    const c = cors.find((x) => x.id === uid);
    if (!c) return;
    if (!c.atende && !window.confirm(`${c.name} não atende este produto. Incluir mesmo assim? A exceção ficará registrada com o seu nome.`)) return;
    setR((x) => {
      const ms = x.membros.filter((m) => m.user_id !== uid);
      const item = x.membros.find((m) => m.user_id === uid) || { user_id: c.id, nome: c.name, photo_id: c.photo_id, qtd: null, ausente: false, excecao: c.atende ? null : { nova: true } };
      const i = antes == null ? ms.length : ms.findIndex((m) => m.user_id === antes);
      ms.splice(i < 0 ? ms.length : i, 0, item);
      return { ...x, membros: ms };
    });
  };
  const rem = (uid) => setR((x) => ({ ...x, membros: x.membros.filter((m) => m.user_id !== uid) }));
  const setM = (uid, patch) => setR((x) => ({ ...x, membros: x.membros.map((m) => (m.user_id === uid ? { ...m, ...patch } : m)) }));
  const onDrop = (antes) => (e) => { e.preventDefault(); e.stopPropagation(); const [, uid] = e.dataTransfer.getData("text/plain").split(":"); add(uid, antes); };
  const [errEsc, setErrEsc] = useState(null);
  const save = async (confEsc = false) => {
    const body = { ...r, confirmar_escala: confEsc === true, tipo: r.tipo || "normal", locais: r.locais || [], confirmacao_reenvio_min: Number(r.confirmacao_reenvio_min || 30), membros: (plantao ? [] : r.membros).map((m) => ({ user_id: m.user_id, qtd: m.qtd ? Number(m.qtd) : null, ausente: !!m.ausente, temporario: !!m.temporario })), qtd_padrao: Number(r.qtd_padrao), prazo_aceite_min: Number(r.prazo_aceite_min), confirmar_excecao: true };
    try {
      if (r.id) { const { data } = await api.put(`/roletas/${r.id}`, body); toast.success(data.pendente ? "Salvo — nova regra vale a partir da próxima volta" : "Roleta salva"); vinculada(data); onSaved(r.id); }
      else { const { data } = await api.post("/roletas", body); toast.success("Roleta criada"); vinculada(data); onSaved(data.id); }
      setErrEsc(null);
    } catch (e) {
      const d = e.response?.data?.detail;
      if (d?.code === "escala_outro_produto") { if (window.confirm(d.message)) save(true); return; }
      if (d?.code === "escala_bloqueio") setErrEsc({ ok: false, mensagem: d.message });
      toast.error(errMsg(e));
    }
  };
  return (
    <div className="space-y-5" data-testid="roleta-editor">
      <Card className="grid gap-3 p-4 md:grid-cols-3">
        <TextField label="Nome da roleta" value={r.nome} onChange={s("nome")} testid="roleta-nome-input" />
        <NativeSelect label={plantao ? "Empreendimento (uma Roleta do Plantão por empreendimento)" : "Produto"} value={r.produto_id} onChange={(v) => setR((x) => ({ ...x, produto_id: v }))} options={[...(plantao ? [] : [{ value: "todos", label: "Todos os produtos" }]), ...produtos.filter((p) => !plantao || p.id !== "imoveis").map((p) => ({ value: p.id, label: p.nome }))]} testid="roleta-produto-select" />
        <Field label="Status"><div className="flex h-9 items-center gap-2"><Switch checked={r.status === "ativa"} onCheckedChange={(v) => s("status")(v ? "ativa" : "pausada")} data-testid="roleta-status-switch" /><span className="text-sm">{r.status === "ativa" ? "Ativa" : "Pausada"}</span></div></Field>
      </Card>
      {plantao ? (
        <Card className="space-y-3 p-4" data-testid="roleta-plantao-config">
          <p className="text-sm">Roleta do Plantão: os corretores entram e saem sozinhos conforme a <b>escala de plantão publicada</b> (dia e horário). Não é preciso anexar corretores. Com só um corretor no plantão não há roleta: o lead vai direto para ele.</p>
          <Field label="Locais de plantão considerados (nenhum marcado = todos)"><div className="flex flex-wrap gap-3">{locais.filter((l) => !r.produto_id || l.empreendimento_id === r.produto_id).map((l) => (
            <label key={l.id} className="flex items-center gap-1 text-sm"><Checkbox checked={(r.locais || []).includes(l.id)} onCheckedChange={(c) => s("locais")(c ? [...(r.locais || []), l.id] : (r.locais || []).filter((x) => x !== l.id))} data-testid={`roleta-local-${l.id}`} />{l.nome}</label>))}</div></Field>
          <TextField className="w-72" label="Reenviar o pedido de confirmação após (min)" type="number" value={r.confirmacao_reenvio_min} onChange={s("confirmacao_reenvio_min")} testid="roleta-reenvio-input" />
        </Card>
      ) : !r.produto_id ? <Empty>Escolha o produto para liberar a montagem da roleta.</Empty> : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-4" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const [t, uid] = e.dataTransfer.getData("text/plain").split(":"); t === "rm" && rem(uid); }} data-testid="roleta-disponiveis">
            <h3 className="mb-3 font-display font-semibold">Corretores disponíveis</h3>
            <div className="space-y-2">{livres.filter((c) => c.atende).map((c) => <Disponivel key={c.id} u={c} onAdd={add} />)}</div>
            {livres.some((c) => !c.atende) && <><p className="mb-2 mt-4 text-xs font-semibold uppercase text-muted-foreground">Não atendem este produto</p>
              <div className="space-y-2">{livres.filter((c) => !c.atende).map((c) => <Disponivel key={c.id} u={c} onAdd={add} disabled />)}</div></>}
            {!livres.length && <p className="text-sm text-muted-foreground">Todos já estão na roleta.</p>}
          </Card>
          <Card className="border-2 border-dashed border-primary/40 bg-primary/5 p-4" onDragOver={(e) => e.preventDefault()} onDrop={onDrop(null)} data-testid="roleta-area">
            <h3 className="mb-3 flex items-center gap-2 font-display font-semibold"><Shuffle className="h-4 w-4" />Área da roleta <span className="text-xs font-normal text-muted-foreground">(arraste para ordenar o rodízio)</span></h3>
            <div className="space-y-2">
              {r.membros.map((m, i) => {
                const dif = m.qtd && Number(m.qtd) !== Number(r.qtd_padrao);
                return (
                  <div key={m.user_id} draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", `rm:${m.user_id}`)} onDragOver={(e) => e.preventDefault()} onDrop={onDrop(m.user_id)}
                    data-testid={`roleta-membro-${m.user_id}`} className={`flex items-center gap-2 rounded-xl border bg-card p-2 ${m.ausente ? "opacity-50" : ""}`}>
                    <GripVertical className="h-4 w-4 cursor-grab text-muted-foreground" />
                    <Checkbox checked={!m.ausente} onCheckedChange={(c) => setM(m.user_id, { ausente: !c })} title="Participando" data-testid={`roleta-participa-${m.user_id}`} />
                    <span className="w-6 text-center font-display text-lg font-bold text-primary">{i + 1}</span>
                    <Avatar u={m} />
                    <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{m.nome}</p>{m.temporario && <p className="text-[10px] font-semibold text-amber-800">temporário, sai no fim do plantão</p>}{m.ausente ? <p className="text-[10px] text-muted-foreground" data-testid={`roleta-desmarcado-${m.user_id}`}>não participando · regras não verificadas{m.excecao || !(cors.find((c) => c.id === m.user_id)?.atende ?? true) ? " (ⓘ não atende este produto)" : ""}</p> : m.excecao && <p className="text-[10px] text-orange-700">exceção de produto</p>}</div>
                    <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${dif ? "bg-amber-400 text-white" : "bg-secondary"}`} data-testid={`roleta-qtd-badge-${m.user_id}`}>x{m.qtd || r.qtd_padrao}</span>
                    <Input type="number" min={1} placeholder="padrão" className="h-7 w-20 text-xs" value={m.qtd || ""} onChange={(e) => setM(m.user_id, { qtd: e.target.value })} data-testid={`roleta-qtd-${m.user_id}`} />
                    <Button size="icon" variant="ghost" className={`h-7 w-7 ${m.temporario ? "invisible" : ""}`} onClick={() => rem(m.user_id)} data-testid={`roleta-remover-${m.user_id}`}><X className="h-4 w-4" /></Button>
                  </div>
                );
              })}
              {!r.membros.length && <p className="py-8 text-center text-sm text-muted-foreground">Arraste os corretores para cá.</p>}
            </div>
          </Card>
        </div>
      )}
      <Card className="grid gap-4 p-4 md:grid-cols-3">
        <Field label="Forma de distribuição *">
          <div className="flex gap-1" data-testid="roleta-forma">
            {[["sequencial", "Sequencial"], ["aleatoria", "Aleatória"]].map(([k, l]) => <button key={k} onClick={() => s("forma")(k)} data-testid={`roleta-forma-${k}`} className={`rounded-full border px-3 py-1 text-sm font-semibold ${(r.forma || "sequencial") === k ? "bg-primary text-white" : ""}`}>{l}</button>)}
          </div>
          <p className="mt-1 text-[11px] text-muted-foreground">{(r.forma || "sequencial") === "sequencial" ? "Segue a ordem da fila (arraste para ordenar)." : "Sorteia entre quem ainda não recebeu na rodada."} Ninguém recebe de novo antes de todos receberem.</p>
        </Field>
        <Field label="Quantidade por vez (padrão)">
          <div className="flex gap-1">
            {[1, 2].map((n) => <button key={n} onClick={() => { setOutro(false); s("qtd_padrao")(n); }} data-testid={`roleta-padrao-${n}`} className={`rounded-full border px-3 py-1 text-sm font-semibold ${!outro && Number(r.qtd_padrao) === n ? "bg-primary text-white" : ""}`}>{n} a {n}</button>)}
            <button onClick={() => setOutro(true)} data-testid="roleta-padrao-outro" className={`rounded-full border px-3 py-1 text-sm font-semibold ${outro ? "bg-primary text-white" : ""}`}>Outro</button>
            {outro && <Input type="number" min={1} className="h-8 w-16" value={r.qtd_padrao} onChange={(e) => s("qtd_padrao")(e.target.value)} data-testid="roleta-padrao-input" />}
          </div>
        </Field>
        <TextField label="Prazo para aceitar (min)" type="number" value={r.prazo_aceite_min} onChange={s("prazo_aceite_min")} testid="roleta-prazo-input" />
        <Field label="Quando o prazo para aceitar acabar"><div className="flex min-h-9 items-center gap-2"><Switch checked={r.repassar_expirado !== false} onCheckedChange={s("repassar_expirado")} aria-label="Repassar ao próximo corretor da roleta" data-testid="roleta-repassar-expirado" /><span className="text-xs">Repassar ao próximo corretor da roleta</span></div>
          <p className="text-[11px] text-muted-foreground">{r.repassar_expirado !== false ? "O gerente é avisado e o próximo corretor recebe o lead." : "O gerente é avisado e o lead fica em Aguardando distribuição."}</p></Field>
        <Field label="Recusa/expiração"><div className="flex h-9 items-center gap-2"><Switch checked={r.perde_vez} onCheckedChange={s("perde_vez")} data-testid="roleta-perde-vez" /><span className="text-xs">Corretor perde o restante da vez</span></div></Field>
        {!plantao && (r.forma || "sequencial") === "sequencial" && <Field label="Manter a ordem alterada nas próximas rodadas"><div className="flex h-9 items-center gap-2"><Switch checked={!!r.manter_ordem} onCheckedChange={s("manter_ordem")} data-testid="roleta-manter-ordem" /><span className="text-xs">{r.manter_ordem ? "Sim" : "Não (volta à ordem padrão)"}</span></div></Field>}
        {!plantao && <><Field label="Dias de funcionamento">
          <div className="flex flex-wrap gap-2">{DIAS.map((d, i) => <label key={d} className="flex items-center gap-1 text-xs"><Checkbox checked={r.dias.includes(i)} onCheckedChange={() => s("dias")(r.dias.includes(i) ? r.dias.filter((x) => x !== i) : [...r.dias, i])} data-testid={`roleta-dia-${i}`} />{d}</label>)}</div>
        </Field>
        <Field label="Horário"><div className="mb-2 flex items-center gap-2"><Switch checked={!!r.h24} onCheckedChange={s("h24")} aria-label="24 horas" data-testid="roleta-h24" /><span className="text-sm font-semibold">24 horas</span></div>
          <div className={`flex items-center gap-2 ${r.h24 ? "opacity-50" : ""}`}><Input type="time" disabled={!!r.h24} value={r.hora_ini} onChange={(e) => s("hora_ini")(e.target.value)} data-testid="roleta-hora-ini" />às<Input type="time" disabled={!!r.h24} value={r.hora_fim} onChange={(e) => s("hora_fim")(e.target.value)} data-testid="roleta-hora-fim" /></div>
          {r.h24 && <p className="mt-1 text-[11px] text-muted-foreground">Os corretores recebem leads o dia todo, nos dias marcados.</p>}</Field>
        <NativeSelect label="Fora do horário" value={r.fora_horario} onChange={s("fora_horario")} options={[{ value: "fila", label: "Fica na fila até o próximo período" }, { value: "sdr", label: "Vai para o SDR distribuir" }]} testid="roleta-fora-horario" /></>}
      </Card>
      {!plantao && <LigarEscala r={r} setR={setR} erro={errEsc} />}
      <Button className="rounded-full" onClick={() => save()} disabled={!r.nome || !r.produto_id} data-testid="roleta-salvar-btn">Salvar roleta</Button>
    </div>
  );
}

function Painel({ id, tick, onChange }) {
  const [p, setP] = useState(null);
  const load = () => api.get(`/roletas/${id}/painel`).then((r) => setP(r.data));
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [id, tick]); // eslint-disable-line
  if (!p) return null;
  const ausente = async (uid, v) => { try { await api.post(`/roletas/${id}/membros/${uid}/ausente`, { ausente: v }); load(); onChange(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-4 p-4" data-testid="roleta-painel">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="font-display text-lg font-semibold">Painel</h3>
        <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${p.em_funcionamento ? "bg-emerald-100 text-emerald-800" : "bg-stone-200"}`} data-testid="roleta-funcionando">{p.em_funcionamento ? "Em funcionamento" : "Fora do horário / pausada"}</span>
        <span className="text-xs text-muted-foreground"><b data-testid="roleta-forma-painel">{p.forma === "aleatoria" ? "Aleatória" : "Sequencial"}</b> · rodada <b data-testid="roleta-rodada">{p.rodada}</b> · leads aguardando: <b data-testid="roleta-fila">{p.fila}</b></span>
        <span className="text-xs" data-testid="roleta-proximo">{p.forma === "aleatoria" ? `Sorteio entre: ${(p.sorteio_entre || []).join(", ") || "-"}` : `Próximo: ${p.proximo || "-"}`} · faltam receber: {(p.faltam || []).join(", ") || "ninguém"}</span>
        {p.pendente && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-900">Nova regra pendente (próxima volta)</span>}
      </div>
      <div className="overflow-x-auto"><table className="w-full text-sm">
        <thead className="text-left text-xs uppercase text-muted-foreground"><tr>{["Corretor", "Por vez", "Na rodada", "Hoje", "Período", "Aceitos", "Recusados", "Expirados", "Tempo médio", ""].map((h) => <th key={h} className="px-2 py-1">{h}</th>)}</tr></thead>
        <tbody>{p.linhas.map((l) => (
          <tr key={l.user_id} className={`border-t ${p.da_vez === l.user_id ? "bg-emerald-50 font-semibold" : ""}`} data-testid={`roleta-painel-${l.user_id}`}>
            <td className="px-2 py-1.5">{l.recebeu_rodada && <span className="mr-1 text-emerald-700" data-testid={`roleta-recebeu-${l.user_id}`}>✓</span>}{l.nome}{p.da_vez === l.user_id && <span className="ml-2 rounded-full bg-emerald-600 px-2 text-[10px] text-white">da vez</span>}{l.fora_notificacoes && <span className="ml-2 rounded-full bg-red-100 px-2 text-[10px] font-semibold text-red-800" data-testid={`roleta-fora-notif-${l.user_id}`}>Fora – notificações desligadas</span>}{l.fora_plantao && <span className="ml-2 rounded-full bg-stone-200 px-2 text-[10px] font-semibold" data-testid={`roleta-fora-plantao-${l.user_id}`}>Fora – não está de plantão</span>}</td>
            {["qtd", "na_volta", "hoje", "periodo", "aceitos", "recusados", "expirados"].map((k) => <td key={k} className="px-2 py-1.5 tabular">{k === "qtd" ? `x${l[k]}` : l[k]}</td>)}
            <td className="px-2 py-1.5 tabular">{l.tempo_medio_aceite_min == null ? "-" : `${l.tempo_medio_aceite_min} min`}</td>
            <td className="px-2 py-1.5">{l.ausente
              ? <Button size="sm" variant="outline" className="h-7 border-emerald-500 text-xs" onClick={() => ausente(l.user_id, false)} data-testid={`roleta-presente-${l.user_id}`}><UserCheck className="mr-1 h-3 w-3" />Ausente · marcar presente</Button>
              : <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => ausente(l.user_id, true)} data-testid={`roleta-ausente-${l.user_id}`}><UserMinus className="mr-1 h-3 w-3" />Marcar ausente</Button>}</td>
          </tr>
        ))}</tbody>
      </table></div>
      <details><summary className="cursor-pointer text-sm font-semibold">Histórico da roleta</summary>
        <ol className="mt-2 space-y-1 border-l pl-4 text-xs" data-testid="roleta-historico">{[...p.historico].reverse().map((h, i) => <li key={i}><span className="text-muted-foreground">{fmtDateTime(h.data)} · {h.usuario}:</span> {h.descricao}</li>)}</ol>
      </details>
    </Card>
  );
}

export default function Roleta() {
  const { can } = useAuth();
  const gerencia = can("roleta.gerenciar");
  const [lista, setLista] = useState([]);
  const [sel, setSel] = useState(null);
  const [tick, setTick] = useState(0);
  const [ptick, setPtick] = useState(0);
  const load = () => api.get("/roletas").then((r) => { setLista(gerencia ? r.data : r.data.filter((x) => x.tipo === "plantao")); return r.data; });
  const abrir = (id) => (gerencia ? api.get(`/roletas/${id}`).then((r) => setSel(r.data)) : setSel(lista.find((x) => x.id === id) || { id, tipo: "plantao" }));
  useEffect(() => { load().then((d) => { const q = new URLSearchParams(window.location.search).get("plantao"); const r = q && d.find((x) => x.id === q); if (r) gerencia ? abrir(r.id) : setSel(r); }); }, []); // eslint-disable-line
  return (
    <div data-testid="roleta-page">
      <PageHead title="Roleta de leads" sub="Monte o rodízio de corretores por produto. Leads novos do produto vão para o corretor da vez.">
        {gerencia && <><Button className="rounded-full" onClick={() => setSel({ ...NOVA })} data-testid="roleta-nova-btn"><Plus className="mr-1 h-4 w-4" />Nova roleta</Button>
        <Button variant="outline" className="rounded-full" onClick={() => setSel({ ...NOVA, tipo: "plantao", nome: "Roleta do Plantão", produto_id: "", dias: [0, 1, 2, 3, 4, 5, 6], hora_ini: "00:00", hora_fim: "23:59" })} data-testid="roleta-nova-plantao-btn"><Plus className="mr-1 h-4 w-4" />Nova Roleta do Plantão</Button></>}
      </PageHead>
      <div className="mb-6 flex flex-wrap gap-2">
        {lista.map((r) => (
          <button key={r.id} onClick={() => abrir(r.id)} data-testid={`roleta-item-${r.id}`} className={`rounded-xl border-2 px-4 py-2 text-left ${sel?.id === r.id ? "border-primary bg-primary/5" : "bg-card"}`}>
            <p className="font-semibold">{r.nome}</p><p className="text-[11px] text-muted-foreground">{r.tipo === "plantao" ? "Roleta do Plantão · pela escala" : r.produto_nome} · {r.membros.length} corretor(es) agora · {r.status}</p>
          </button>
        ))}
        {!lista.length && !sel && <Empty>Nenhuma roleta ainda. Crie uma por loteamento.</Empty>}
      </div>
      {sel && <div className="space-y-6">
        {sel.id && can("roleta.ordem") && <RoletaOrdem key={`o-${sel.id}-${tick}`} id={sel.id} onChange={() => { setPtick((t) => t + 1); if (gerencia) abrir(sel.id); }} />}
        {sel.id && (sel.tipo === "plantao" ? <PainelPlantao key={`${sel.id}-${tick}-${ptick}`} id={sel.id} /> : <>{sel.escala?.ativo && <StatusEscala id={sel.id} tick={tick * 1000 + ptick} />}<Painel id={sel.id} tick={tick * 1000 + ptick} onChange={() => abrir(sel.id)} /></>)}
        {gerencia && <Editor inicial={sel} onSaved={(id) => { load(); abrir(id); setTick((t) => t + 1); }} />}
      </div>}
    </div>
  );
}
