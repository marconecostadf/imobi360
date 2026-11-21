import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { DIAS, br, hoje, iso, parse } from "@/lib/escala";
import { NativeSelect, TextField } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { useAuth } from "@/context/Auth";
import { turnoDe } from "@/components/escala/Turnos";
import { erroEscala } from "@/components/escala/ErroEscala";

export const XTXT = "-x-x-x-x-x-x-x-";

// Célula de dia/turno excluído (sem plantão) — preenchida com -x-x-x- em cinza; motivo no hover/toque
export function XCel({ c, testid }) {
  return <div title={`Sem plantão – ${c.motivo}`} onClick={() => toast.info(`Sem plantão – ${c.motivo}`)} className="cursor-help select-none overflow-hidden whitespace-nowrap rounded-md bg-muted px-1.5 py-1 text-center font-mono text-[11px] tracking-tighter text-muted-foreground" data-testid={testid || `xcel-${c.local_id}-${c.periodo_id}-${c.data}`}>{XTXT}</div>;
}

export const xDe = (xs, d, lid, pid) => (xs || []).find((c) => c.data === d && c.local_id === lid && c.periodo_id === pid);

const VAZIO = { modo: "data", datas: [], inicio: "", fim: "", dias: [], turno: "dia", motivo: "" };
const st = (x) => (x.fim < hoje() ? "encerradas" : x.inicio > hoje() ? "futuras" : "vigentes");

function Form({ local, inicial, onSaved, onCancel }) {
  const [f, setF] = useState(inicial);
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const turnos = [...new Set((local.periodos || []).map((p) => p.turno || turnoDe(p)))];
  const salvar = async (confirmar = false) => {
    const body = { ...f, datas: f.modo === "data" ? [f.inicio] : f.datas, confirmar };
    try {
      const { data } = f.id ? await api.put(`/local-exclusoes/${f.id}`, body) : await api.post(`/plantao-locais/${local.id}/exclusoes`, body);
      toast.success(data.retirados ? `Exclusão salva – ${data.retirados} corretor(es) retirado(s) e avisado(s)` : "Exclusão salva");
      onSaved(data);
    } catch (e) {
      const d = e.response?.data?.detail;
      if (d?.code === "exclusao_com_corretores") { if (window.confirm(d.message)) salvar(true); } else erroEscala(e);
    }
  };
  return (
    <div className="space-y-3 rounded-lg border bg-secondary/30 p-3" data-testid="exclusao-form">
      <div className="flex flex-wrap gap-1">{[["data", "Uma data"], ["periodo", "Período"], ["datas", "Várias datas"]].map(([k, l]) => (
        <button key={k} type="button" onClick={() => s("modo")(k)} className={`rounded-full border px-3 py-1 text-xs font-semibold ${f.modo === k ? "bg-primary text-primary-foreground" : ""}`} data-testid={`exclusao-modo-${k}`}>{l}</button>))}</div>
      {f.modo === "data" && <DateField label="Data" value={f.inicio} onChange={s("inicio")} testid="exclusao-data" />}
      {f.modo === "periodo" && <div className="grid grid-cols-2 gap-2"><DateField label="Data inicial" value={f.inicio} onChange={s("inicio")} testid="exclusao-inicio" /><DateField label="Data final" value={f.fim} onChange={s("fim")} testid="exclusao-fim" /></div>}
      {f.modo === "datas" && <div data-testid="exclusao-calendario"><Calendar mode="multiple" selected={f.datas.map(parse)} onSelect={(ds) => s("datas")((ds || []).map(iso).sort())} />
        <p className="text-xs text-muted-foreground" data-testid="exclusao-datas-sel">{f.datas.length ? f.datas.map((d) => br(d).slice(0, 5)).join(", ") : "Clique nas datas no calendário"}</p></div>}
      {f.modo === "periodo" && <div><p className="mb-1 text-xs font-semibold uppercase text-muted-foreground">Dias da semana (opcional – nenhum = todos)</p>
        <div className="flex flex-wrap gap-1">{DIAS.map((d, i) => (
          <button key={d} type="button" onClick={() => s("dias")(f.dias.includes(i) ? f.dias.filter((x) => x !== i) : [...f.dias, i])} className={`rounded-full border px-3 py-1 text-xs font-semibold ${f.dias.includes(i) ? "bg-primary text-primary-foreground" : ""}`} data-testid={`exclusao-dia-${i}`}>{d}</button>))}</div></div>}
      <div className="grid gap-2 sm:grid-cols-2">
        <NativeSelect label="Turno excluído" value={f.turno} onChange={s("turno")} placeholder="" testid="exclusao-turno"
          options={[{ value: "dia", label: "Dia todo" }, ...(turnos.includes("manha") ? [{ value: "manha", label: "Somente manhã" }] : []), ...(turnos.includes("tarde") ? [{ value: "tarde", label: "Somente tarde" }] : [])]} />
        <TextField label="Motivo (opcional)" value={f.motivo} onChange={s("motivo")} placeholder="Feriado, Stand fechado, Evento…" testid="exclusao-motivo" />
      </div>
      <div className="flex gap-2"><Button size="sm" onClick={() => salvar()} data-testid="exclusao-salvar">Salvar exclusão</Button><Button size="sm" variant="ghost" onClick={onCancel} data-testid="exclusao-cancelar">Cancelar</Button></div>
    </div>
  );
}

export function Exclusoes({ locais }) {
  const { can } = useAuth();
  const ger = can("escala.local_exclusoes");
  const [lid, setLid] = useState("");
  const [xs, setXs] = useState([]);
  const [filtro, setFiltro] = useState("vigentes");
  const [ed, setEd] = useState(null);
  const local = locais.find((l) => l.id === lid);
  const load = () => lid && api.get(`/plantao-locais/${lid}/exclusoes`).then((r) => setXs(r.data));
  useEffect(() => { if (!lid && locais.length) setLid(locais[0].id); }, [locais, lid]);
  useEffect(() => { setEd(null); load(); }, [lid]); // eslint-disable-line react-hooks/exhaustive-deps
  const rem = async (x) => {
    if (!window.confirm(`Remover a exclusão ${x.descricao}? O dia/turno volta a ter plantão (vaga em aberto).`)) return;
    try { const { data } = await api.delete(`/local-exclusoes/${x.id}`); toast.success(`Exclusão removida – ${data.vagas} vaga(s) em aberto`); load(); } catch (e) { erroEscala(e); }
  };
  const lista = xs.filter((x) => filtro === "todas" || st(x) === filtro);
  return (
    <div className="space-y-2 border-t pt-3" data-testid="exclusoes">
      <p className="text-sm font-semibold">Datas e períodos de exclusão (sem plantão)</p>
      <NativeSelect label="Local" value={lid} onChange={setLid} options={locais.map((l) => ({ value: l.id, label: l.nome }))} placeholder="" testid="exclusoes-local" />
      <div className="flex flex-wrap items-center gap-1">{["vigentes", "futuras", "encerradas", "todas"].map((k) => (
        <button key={k} type="button" onClick={() => setFiltro(k)} className={`rounded-full border px-2 py-0.5 text-[11px] capitalize ${filtro === k ? "bg-primary text-primary-foreground" : ""}`} data-testid={`exclusoes-filtro-${k}`}>{k}</button>))}
        {ger && local && !ed && <Button size="sm" variant="outline" className="ml-auto" onClick={() => setEd(VAZIO)} data-testid="exclusao-incluir"><Plus className="mr-1 h-4 w-4" />Incluir exclusão</Button>}</div>
      {ed && local && <Form local={local} inicial={ed} onSaved={(x) => { setEd(null); if (x && filtro !== "todas") setFiltro(st(x)); load(); }} onCancel={() => setEd(null)} />}
      {lista.map((x) => (
        <div key={x.id} className="flex items-start justify-between gap-2 rounded-lg border p-2 text-xs" data-testid={`exclusao-${x.id}`}>
          <div><p className="font-semibold" data-testid={`exclusao-desc-${x.id}`}>{x.descricao}</p><p className="text-muted-foreground">por {x.updated_by || x.created_by}</p></div>
          {ger && <div className="flex"><Button size="icon" variant="ghost" onClick={() => setEd({ ...x, inicio: x.inicio, fim: x.fim })} data-testid={`exclusao-editar-${x.id}`}><Pencil className="h-4 w-4" /></Button>
            <Button size="icon" variant="ghost" onClick={() => rem(x)} data-testid={`exclusao-remover-${x.id}`}><Trash2 className="h-4 w-4" /></Button></div>}
        </div>
      ))}
      {!lista.length && <p className="text-xs text-muted-foreground" data-testid="exclusoes-vazia">Nenhuma exclusão{filtro === "todas" ? "" : ` ${filtro.slice(0, -1)}`}.</p>}
    </div>
  );
}
