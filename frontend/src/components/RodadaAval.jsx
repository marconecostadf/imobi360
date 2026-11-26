import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card, TextField, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { ApagarColuna } from "@/components/KanbanColunas";

export function SessoesLista({ uid }) {
  const [ss, setSs] = useState([]);
  const base = uid ? `/users/${uid}/sessoes` : "/me/sessoes";
  const load = () => api.get(uid ? base : "/me/sessoes/ativas").then((r) => setSs(r.data)).catch(() => {});
  useEffect(() => { load(); }, [uid]); // eslint-disable-line
  const fim = async (id) => { if (!window.confirm("Encerrar esta sessão? O aparelho será desconectado.")) return; try { await api.delete(`${base}/${id}`); toast.success("Sessão encerrada"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const naoFui = async () => { try { const { data } = await api.post("/me/sessoes/nao-fui-eu"); toast.success(`${data.encerradas} sessão(ões) encerrada(s)`); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-2" data-testid="sessoes-lista">
      <h3 className="font-display font-semibold">Sessões ativas</h3>
      {ss.map((s) => (
        <div key={s.id} className="flex items-center justify-between border-t py-2 text-sm" data-testid={`sessao-${s.id}`}>
          <span><b className="capitalize">{s.tipo}</b> · {s.aparelho} · login {fmtDateTime(s.login_em)}{s.atual ? " · esta sessão" : ""}</span>
          {!s.atual && <Button size="sm" variant="outline" onClick={() => fim(s.id)} data-testid={`sessao-encerrar-${s.id}`}>Encerrar sessão</Button>}
        </div>))}
      {!uid && ss.length > 1 && <Button size="sm" variant="destructive" onClick={naoFui} data-testid="sessao-nao-fui-eu">Não fui eu – encerrar as outras sessões</Button>}
    </Card>
  );
}

export function NovoAcessoAviso() {
  const sid = new URLSearchParams(window.location.search).get("novo_acesso");
  const [ok, setOk] = useState(false);
  if (!sid || ok) return null;
  return (
    <Card className="mb-4 border-amber-400 bg-amber-50 space-y-2" data-testid="novo-acesso-aviso">
      <p className="font-semibold">Novo acesso à sua conta. Foi você?</p>
      <div className="flex gap-2"><Button size="sm" onClick={() => setOk(true)} data-testid="novo-acesso-fui-eu">Fui eu</Button>
        <Button size="sm" variant="destructive" onClick={() => api.post("/me/sessoes/nao-fui-eu").then(() => { toast.success("Outras sessões encerradas"); setOk(true); }).catch((e) => toast.error(errMsg(e)))} data-testid="novo-acesso-nao-fui-eu">Não fui eu – encerrar as outras sessões</Button></div>
    </Card>
  );
}

export function SessoesRegra() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/config/sessoes-regra").then((r) => setD(r.data)); }, []);
  return <Card data-testid="sessoes-regra"><h3 className="mb-2 font-display font-semibold">Segurança / Sessões por perfil</h3>
    {(d?.regras || []).map((r) => <p key={r.perfil} className="text-sm"><b>{r.perfil}</b>: {r.limite} · aviso de novo acesso</p>)}</Card>;
}

export function Hierarquia({ roles, label }) {
  return <Card data-testid="hierarquia"><h3 className="mb-2 font-display font-semibold">Hierarquia (de cima para baixo)</h3>
    <ol className="list-decimal pl-5 text-sm">{(roles || []).map((r) => <li key={r} data-testid={`hierarquia-${r}`}>{label?.[r] || r}</li>)}</ol>
    <p className="mt-1 text-xs text-muted-foreground">Aprovações e avisos sobem nesta ordem (do Gerente para o Gerente Administrativo/Administrador).</p></Card>;
}

export function AvalCfg() {
  const { can } = useAuth();
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/avaliacoes/config").then((r) => setC(r.data)); }, []);
  if (!c) return null;
  const setL = (i, p) => setC({ ...c, lembretes: c.lembretes.map((l, j) => (j === i ? { ...l, ...p } : l)) });
  const salvar = () => api.put("/avaliacoes/config", c).then(() => toast.success("Lembretes salvos")).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="max-w-2xl space-y-3" data-testid="aval-cfg">
      <h3 className="font-display font-semibold">Avaliações – lembretes</h3>
      {c.lembretes.map((l, i) => (
        <div key={i} className="flex flex-wrap items-center gap-2" data-testid={`aval-lembrete-${i}`}>
          <Input className="w-20" type="number" min="1" value={l.qtd} onChange={(e) => setL(i, { qtd: e.target.value })} data-testid={`aval-lembrete-${i}-qtd`} />
          <select className="h-9 rounded-md border px-2 text-sm" value={l.unidade} onChange={(e) => setL(i, { unidade: e.target.value })} data-testid={`aval-lembrete-${i}-unidade`}>{["dias", "horas", "minutos"].map((u) => <option key={u}>{u}</option>)}</select>
          <span className="text-sm">antes, para</span>
          <select className="h-9 rounded-md border px-2 text-sm" value={l.para} onChange={(e) => setL(i, { para: e.target.value })} data-testid={`aval-lembrete-${i}-para`}><option value="ambos">corretor e superiores</option><option value="corretor">corretor</option><option value="superiores">superiores convocados</option></select>
          <Button size="sm" variant="ghost" onClick={() => setC({ ...c, lembretes: c.lembretes.filter((_, j) => j !== i) })} data-testid={`aval-lembrete-${i}-excluir`}>excluir</Button>
        </div>))}
      <Button size="sm" variant="outline" onClick={() => setC({ ...c, lembretes: [...c.lembretes, { qtd: 30, unidade: "minutos", para: "ambos" }] })} data-testid="aval-lembrete-add">Incluir lembrete</Button>
      <TextField label="Reenviar convocação sem resposta (horas antes)" type="number" value={c.reenvio_horas} onChange={(v) => setC({ ...c, reenvio_horas: v })} testid="aval-reenvio" />
      {can("avaliacoes.config") && <Button onClick={salvar} data-testid="aval-cfg-salvar">Salvar</Button>}
    </Card>
  );
}

export function FileirasCfg() {
  const [fs, setFs] = useState(null);
  const [arr, setArr] = useState(null);
  const [apagar, setApagar] = useState(null);
  const { can } = useAuth();
  const load = () => api.get("/crm/fileiras").then((r) => setFs(r.data));
  useEffect(() => { load(); }, []);
  if (!fs) return null;
  const set = (i, p) => setFs(fs.map((f, j) => (j === i ? { ...f, ...p } : f)));
  const salvar = async (confirmar = false) => {
    try { const { data } = await api.put("/crm/fileiras", { fileiras: fs, confirmar }); toast.success(data.migrados ? `Salvo – ${data.migrados} lead(s) migrado(s)` : "Fileiras salvas"); load(); }
    catch (e) { const d = e.response?.data?.detail; if (d?.code === "confirmar_migracao") { if (window.confirm(d.message)) salvar(true); } else toast.error(errMsg(e)); }
  };
  const drop = (i) => { if (arr === null || arr === i) return; const n = [...fs]; const [x] = n.splice(arr, 1); n.splice(i, 0, x); setFs(n.map((f, k) => ({ ...f, ordem: k + 1 }))); setArr(null); };
  return (
    <Card className="max-w-3xl space-y-2" data-testid="fileiras-cfg">
      <h3 className="font-display font-semibold">Fileiras do Kanban</h3>
      <p className="text-xs text-muted-foreground">"Todos" é sempre a primeira. Ao remover, os leads vão para a fileira anterior (ou a seguinte, se for a primeira).</p>
      {fs.map((f, i) => (
        <div key={f.id || i} draggable onDragStart={() => setArr(i)} onDragOver={(e) => e.preventDefault()} onDrop={() => drop(i)} className="flex flex-wrap items-center gap-2 rounded-lg border p-2" data-testid={`fileira-${i}`}>
          <span className="cursor-grab">⠿</span>
          <Input className="w-20" type="number" value={f.ordem} onChange={(e) => set(i, { ordem: e.target.value })} data-testid={`fileira-${i}-ordem`} title="Ordem" />
          <Input className="w-48" value={f.nome} onChange={(e) => set(i, { nome: e.target.value })} data-testid={`fileira-${i}-nome`} />
          <input type="color" value={f.cor || "#0D5C3A"} onChange={(e) => set(i, { cor: e.target.value })} data-testid={`fileira-${i}-cor`} />
          <label className="flex items-center gap-1 text-sm"><Checkbox checked={f.ativa !== false} onCheckedChange={(v) => set(i, { ativa: !!v })} data-testid={`fileira-${i}-ativa`} />Ativa</label>
          <span className="text-xs text-muted-foreground">{f.leads || 0} leads{f.sistema ? " · do sistema" : ""}</span>
          {!f.sistema && <Button size="sm" variant="ghost" className="text-red-700" onClick={() => setFs(fs.filter((_, j) => j !== i))} data-testid={`fileira-${i}-remover`}>Remover</Button>}
          {f.id && f.ativa !== false && can("crm.colunas_apagar") && <Button size="sm" variant="outline" className="border-red-300 text-red-700" onClick={() => setApagar(f.id)} data-testid={`fileira-${i}-apagar`}>Apagar coluna</Button>}
        </div>))}
      <div className="flex gap-2"><Button variant="outline" onClick={() => setFs([...fs, { nome: "Nova fileira", cor: "#0D5C3A", ordem: fs.length + 1, ativa: true }])} data-testid="fileira-add">Criar fileira</Button>
        <Button onClick={() => salvar()} data-testid="fileiras-salvar">Salvar</Button></div>
      {apagar && <ApagarColuna cid={apagar} onClose={() => setApagar(null)} onDone={() => { setApagar(null); load(); }} />}
    </Card>
  );
}
