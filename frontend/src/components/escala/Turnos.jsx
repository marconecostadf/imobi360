import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { DIAS, br } from "@/lib/escala";
import { useAuth } from "@/context/Auth";
import { Card, NativeSelect, TextField } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { erroEscala } from "@/components/escala/ErroEscala";

// Preferência de turno, grade de quantidade por dia e exceções — espelhado em mobile/src/components/escala/Turnos.tsx
export const turnoDe = (p) => p.turno || (p.inicio < "12:00" && p.fim <= "14:00" ? "manha" : p.inicio >= "12:00" && p.inicio < "18:00" && p.fim <= "19:00" ? "tarde" : "outro");
const ATALHOS = [["Sem preferência", 50], ["Só manhã", 100], ["Só tarde", 0]];

function PrefForm({ ger, cors, locais, onSaved }) {
  const F0 = { corretor_id: "", local_id: "", manha: 50, obrigatoria: false, validade_ate: "", obs: "", motivo: "" };
  const [f, setF] = useState(F0);
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const salvar = async () => { try { await api.post("/escala/preferencias", { ...f, local_id: f.local_id || null, validade_ate: f.validade_ate || null }); toast.success(ger ? "Preferência salva" : "Solicitação enviada ao gerente"); setF(F0); onSaved(); } catch (e) { erroEscala(e); } };
  return (
    <Card className="space-y-3" data-testid="pref-form">
      <h3 className="font-display text-lg font-semibold">{ger ? "Preferência de turno" : "Solicitar alteração da minha preferência"}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        {ger && <NativeSelect label="Corretor" value={f.corretor_id} onChange={s("corretor_id")} options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="pref-corretor" />}
        <NativeSelect label="Escala" value={f.local_id} onChange={s("local_id")} options={locais.filter((l) => l.ativo !== false).map((l) => ({ value: l.id, label: l.nome }))} placeholder="Todas (padrão)" testid="pref-local" />
        <TextField label="Manhã (%)" type="number" min="0" max="100" value={f.manha} onChange={(v) => s("manha")(Math.max(0, Math.min(100, Number(v) || 0)))} testid="pref-manha" />
        <TextField label="Tarde (%)" type="number" min="0" max="100" value={100 - f.manha} onChange={(v) => s("manha")(100 - Math.max(0, Math.min(100, Number(v) || 0)))} testid="pref-tarde" />
      </div>
      <div className="flex flex-wrap gap-1">{ATALHOS.map(([l, m]) => <button key={l} type="button" onClick={() => setF((x) => ({ ...x, manha: m, obrigatoria: m === 50 ? false : x.obrigatoria }))} className={`rounded-full border px-3 py-1 text-xs font-semibold ${f.manha === m ? "bg-primary text-primary-foreground" : ""}`} data-testid={`pref-atalho-${m}`}>{l}</button>)}</div>
      <div className="grid gap-3 sm:grid-cols-2">
        <DateField label="Válida até (opcional)" value={f.validade_ate} onChange={s("validade_ate")} testid="pref-validade" />
        <TextField label="Observação" value={f.obs} onChange={s("obs")} testid="pref-obs" />
        {!ger && <TextField label="Motivo" value={f.motivo} onChange={s("motivo")} testid="pref-motivo" />}
      </div>
      {ger && [0, 100].includes(f.manha) && <label className="flex items-center gap-2 text-sm"><Switch checked={f.obrigatoria} onCheckedChange={s("obrigatoria")} data-testid="pref-obrigatoria" />Obrigatória (vira restrição: nunca no outro turno)</label>}
      <Button onClick={salvar} data-testid="pref-salvar">{ger ? "Salvar preferência" : "Enviar solicitação"}</Button>
    </Card>
  );
}

export function Preferencias() {
  const { can } = useAuth();
  const ger = can("escala.gerenciar");
  const [items, setItems] = useState([]);
  const [cors, setCors] = useState([]);
  const [locais, setLocais] = useState([]);
  const load = useCallback(() => api.get("/escala/preferencias").then((r) => setItems(r.data)), []);
  useEffect(() => { load(); api.get("/plantao-locais").then((r) => setLocais(r.data)); ger && api.get("/escala/corretores").then((r) => setCors(r.data)); }, [load, ger]);
  const decidir = async (id, aprovar) => { try { await api.post(`/escala/preferencias/${id}/decidir`, { aprovar }); load(); } catch (e) { erroEscala(e); } };
  const rem = async (id) => { try { await api.delete(`/escala/preferencias/${id}`); load(); } catch (e) { erroEscala(e); } };
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_520px]" data-testid="escala-preferencias">
      <Card className="space-y-2">
        <h3 className="font-display text-lg font-semibold">{ger ? "Preferências cadastradas" : "Minha preferência de turno"}</h3>
        <p className="text-xs text-muted-foreground">Sem cadastro = sem preferência (50% manhã / 50% tarde).</p>
        {items.map((x) => (
          <div key={x.id} className="flex flex-wrap items-center justify-between gap-2 border-b py-2 text-sm last:border-0" data-testid={`pref-${x.id}`}>
            <span><b>{x.corretor_nome}</b> · Manhã {x.manha}% / Tarde {x.tarde}% · {x.local_nome || "todas as escalas"}{x.obrigatoria ? " · OBRIGATÓRIA" : ""}{x.validade_ate ? ` · até ${br(x.validade_ate)}` : ""}{x.obs ? ` · ${x.obs}` : ""}
              <span className={`ml-2 rounded-full px-2 py-0.5 text-[10px] font-bold ${x.status === "aprovada" ? "bg-emerald-100 text-emerald-800" : x.status === "pendente" ? "bg-amber-100 text-amber-800" : "bg-slate-100"}`}>{x.status}</span>
              {x.motivo && <span className="block text-xs text-muted-foreground">Motivo: {x.motivo}</span>}</span>
            <span className="flex gap-1">
              {ger && x.status === "pendente" && <><Button size="sm" onClick={() => decidir(x.id, true)} data-testid={`pref-aprovar-${x.id}`}>Aprovar</Button><Button size="sm" variant="outline" onClick={() => decidir(x.id, false)} data-testid={`pref-recusar-${x.id}`}>Recusar</Button></>}
              {(ger || x.status === "pendente") && <Button size="icon" variant="ghost" onClick={() => rem(x.id)} data-testid={`pref-remover-${x.id}`}><Trash2 className="h-4 w-4" /></Button>}
            </span>
          </div>
        ))}
        {!items.length && <p className="text-sm text-muted-foreground" data-testid="pref-vazio">Nenhuma preferência cadastrada.</p>}
      </Card>
      <PrefForm ger={ger} cors={cors} locais={locais} onSaved={load} />
    </div>
  );
}

export function QtdGrid({ f, setF }) {
  const v = (d, pid) => (f.qtd?.[d]?.[pid] ?? "");
  const set = (dias, pid, val) => setF((x) => { const q = { ...(x.qtd || {}) }; dias.filter((d) => x.dias.includes(d)).forEach((d) => { q[d] = { ...(q[d] || {}), [pid]: val }; }); return { ...x, qtd: q }; });
  const ids = f.periodos.map((p, i) => p.id || `novo${i}`);
  const abaixo = f.periodos.flatMap((p) => f.dias.filter((d) => { const x = f.qtd?.[d]?.[p.id]; return x !== undefined && x !== "" && x !== "TODOS" && Number(x) < Number(p.vagas || 1); }).map((d) => `${DIAS[d]} ${p.nome}: ${f.qtd[d][p.id]} (período: ${p.vagas})`));
  return (
    <div className="space-y-1" data-testid="qtd-grid"><p className="text-xs font-semibold uppercase text-muted-foreground">Quantidade de corretores por plantão (número ou TODOS). Célula vazia = usa as vagas do período</p>
      {abaixo.length > 0 && <div className="rounded border border-red-300 bg-red-50 p-2 text-xs text-red-800" data-testid="qtd-grade-abaixo">
        <b>Grade abaixo das vagas do período</b> – o gerador usa o valor da grade: {abaixo.join("; ")}.
        <button type="button" className="ml-2 rounded border border-red-400 bg-white px-2 py-0.5 font-semibold" data-testid="qtd-limpar-grade"
          onClick={() => { if (window.confirm("Limpar toda a grade deste local? Os dias passam a usar as vagas do período. Depois clique em Salvar.")) setF((x) => ({ ...x, qtd: {} })); }}>Limpar grade / usar vagas do período</button></div>}
      {!f.periodos.every((p) => p.id) && <p className="text-xs text-amber-700">Salve o local uma vez para definir a quantidade por dia dos períodos novos.</p>}
      <table className="text-xs"><thead><tr><th className="p-1 text-left">Dia</th>{f.periodos.map((p, i) => <th key={i} className="p-1">{p.nome}</th>)}</tr></thead>
        <tbody>{DIAS.map((dn, d) => (
          <tr key={d}><td className="p-1 font-semibold">{dn}</td>
            {f.periodos.map((p, i) => <td key={i} className="p-1">{f.dias.includes(d) && p.id
              ? <input className="h-7 w-20 rounded border px-1 uppercase placeholder:normal-case" value={v(d, ids[i])} placeholder="vazio" onChange={(e) => set([d], ids[i], e.target.value.toUpperCase())} data-testid={`qtd-${d}-${i}`} />
              : <span className="text-muted-foreground">{f.dias.includes(d) ? "—" : "Sem plantão"}</span>}</td>)}</tr>))}
        </tbody></table>
      {f.periodos.every((p) => p.id) && <div className="flex flex-wrap gap-1">{[["Aplicar a Seg a Sex", [1, 2, 3, 4, 5]], ["Aplicar ao fim de semana", [0, 6]], ["Aplicar a todos os dias", [0, 1, 2, 3, 4, 5, 6]]].map(([l, ds]) => (
        <button key={l} type="button" className="rounded-full border px-2 py-0.5 text-[11px]" data-testid={`qtd-atalho-${ds.length}`}
          onClick={() => { const val = window.prompt(`${l}: quantidade (número ou TODOS) para ${f.periodos.map((p) => p.nome).join(" e ")}`); if (val != null) f.periodos.forEach((p) => set(ds, p.id, val.trim().toUpperCase())); }}>{l}</button>))}</div>}
    </div>
  );
}

export function Excecoes() {
  const [items, setItems] = useState([]);
  const [locais, setLocais] = useState([]);
  const F0 = { local_id: "", inicio: "", fim: "", dias: [], turnos: "ambos", qtd: "", motivo: "" };
  const [f, setF] = useState(F0);
  const [edit, setEdit] = useState(null);
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const load = useCallback(() => api.get("/escala/qtd-excecoes").then((r) => setItems(r.data)), []);
  useEffect(() => { load(); api.get("/plantao-locais").then((r) => setLocais(r.data.filter((l) => l.ativo !== false))); }, [load]);
  const salvar = async () => {
    try {
      const { data } = edit ? await api.put(`/escala/qtd-excecoes/${edit}`, f) : await api.post("/escala/qtd-excecoes", f);
      toast.success("Exceção salva"); setF(F0); setEdit(null); load();
      if (data.escalas_afetadas && window.confirm("Este período já tem escala gerada/publicada. Regerar os dias afetados agora? (completa sem retirar os já escalados e avisa os incluídos)")) {
        const r = await api.post(`/escala/qtd-excecoes/${data.id}/regerar`); toast.success(`${r.data.incluidos} vaga(s) incluída(s)`);
      }
    } catch (e) { erroEscala(e); }
  };
  const rem = async (id) => { if (!window.confirm("Excluir esta exceção?")) return; await api.delete(`/escala/qtd-excecoes/${id}`); load(); };
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_420px]" data-testid="escala-excecoes">
      <Card className="space-y-2"><h3 className="font-display text-lg font-semibold">Exceções de quantidade</h3>
        <p className="text-xs text-muted-foreground">Prevalecem sobre a quantidade padrão; sobrepostas, vale a maior ("TODOS" é a maior).</p>
        {items.map((x) => (
          <div key={x.id} className="flex items-center justify-between border-b py-2 text-sm last:border-0" data-testid={`exc-${x.id}`}>
            <span><b>{x.local_nome}</b> · {br(x.inicio)}{x.fim !== x.inicio ? ` a ${br(x.fim)}` : ""} · {x.dias?.length ? x.dias.map((d) => DIAS[d]).join(", ") : "todos os dias"} · {x.turnos === "ambos" ? "Manhã e Tarde" : x.turnos === "manha" ? "Manhã" : "Tarde"} · <b>{x.qtd === "TODOS" ? "TODOS" : `${x.qtd} corretor(es)`}</b><span className="block text-xs text-muted-foreground">{x.motivo}</span></span>
            <span className="flex gap-1"><Button size="sm" variant="outline" onClick={() => { setEdit(x.id); setF({ local_id: x.local_id, inicio: x.inicio, fim: x.fim, dias: x.dias || [], turnos: x.turnos, qtd: String(x.qtd), motivo: x.motivo }); }} data-testid={`exc-editar-${x.id}`}>Editar</Button>
              <Button size="icon" variant="ghost" onClick={() => rem(x.id)} data-testid={`exc-remover-${x.id}`}><Trash2 className="h-4 w-4" /></Button></span>
          </div>))}
        {!items.length && <p className="text-sm text-muted-foreground">Nenhuma exceção cadastrada.</p>}
      </Card>
      <Card className="space-y-3" data-testid="exc-form"><h3 className="font-display text-lg font-semibold">{edit ? "Editar exceção" : "+ Exceção de quantidade"}</h3>
        <NativeSelect label="Escala" value={f.local_id} onChange={s("local_id")} options={locais.map((l) => ({ value: l.id, label: l.nome }))} testid="exc-local" />
        <div className="grid grid-cols-2 gap-2"><DateField label="Data inicial" value={f.inicio} onChange={(v) => setF((x) => ({ ...x, inicio: v, fim: x.fim || v }))} testid="exc-inicio" /><DateField label="Data final" value={f.fim} onChange={s("fim")} testid="exc-fim" /></div>
        <div className="flex flex-wrap gap-1"><span className="text-xs text-muted-foreground">Dias (nenhum = todos):</span>{DIAS.map((d, i) => <button key={d} type="button" onClick={() => s("dias")(f.dias.includes(i) ? f.dias.filter((x) => x !== i) : [...f.dias, i])} className={`rounded-full border px-2 py-0.5 text-xs ${f.dias.includes(i) ? "bg-primary text-primary-foreground" : ""}`} data-testid={`exc-dia-${i}`}>{d}</button>)}</div>
        <NativeSelect label="Turnos" value={f.turnos} onChange={s("turnos")} options={[{ value: "ambos", label: "Manhã e Tarde" }, { value: "manha", label: "Manhã" }, { value: "tarde", label: "Tarde" }]} placeholder="" testid="exc-turnos" />
        <div className="flex items-end gap-2"><TextField label="Quantidade" value={f.qtd} onChange={(v) => s("qtd")(v.toUpperCase())} placeholder="ex.: 4" testid="exc-qtd" /><Button variant={f.qtd === "TODOS" ? "default" : "outline"} onClick={() => s("qtd")("TODOS")} data-testid="exc-todos">TODOS</Button></div>
        <TextField label="Motivo" value={f.motivo} onChange={s("motivo")} testid="exc-motivo" />
        <div className="flex gap-2"><Button onClick={salvar} data-testid="exc-salvar">Salvar exceção</Button>{edit && <Button variant="ghost" onClick={() => { setEdit(null); setF(F0); }}>Cancelar</Button>}</div>
      </Card>
    </div>
  );
}

export function TurnoStats({ plantoes }) {
  const [prefs, setPrefs] = useState([]);
  useEffect(() => { api.get("/escala/preferencias").then((r) => setPrefs(r.data.filter((x) => x.status === "aprovada"))); }, []);
  const por = {};
  plantoes.filter((p) => p.corretor_id && !p.todos && ["manha", "tarde"].includes(p.turno)).forEach((p) => { const x = (por[p.corretor_id] ||= { nome: p.corretor_nome, m: 0, t: 0 }); x[p.turno === "manha" ? "m" : "t"] += 1; });
  const linhas = Object.entries(por).sort((a, b) => a[1].nome.localeCompare(b[1].nome));
  if (!linhas.length) return null;
  return (
    <div className="flex flex-wrap gap-2 text-xs" data-testid="turno-stats">
      {linhas.map(([id, x]) => {
        const tot = x.m + x.t, pm = Math.round((100 * x.m) / tot), des = (prefs.find((p) => p.corretor_id === id && !p.local_id) || prefs.find((p) => p.corretor_id === id))?.manha ?? 50;
        return <span key={id} className={`rounded-lg border px-2 py-1 ${Math.abs(pm - des) <= 10 ? "border-emerald-300 bg-emerald-50 text-emerald-900" : "border-amber-300 bg-amber-50 text-amber-900"}`} data-testid={`turno-stat-${id}`}>
          <b>{x.nome}</b>: Manhã {x.m} ({pm}%) | Tarde {x.t} ({100 - pm}%) · desejado {des}/{100 - des}</span>;
      })}
    </div>
  );
}
