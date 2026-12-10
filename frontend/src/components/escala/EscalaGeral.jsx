import { useEffect, useRef, useState } from "react";
import { toPng } from "html-to-image";
import { FileDown, ImageDown, ChevronLeft, ChevronRight, Info } from "lucide-react";
import { api, openBlob } from "@/lib/api";
import { addDays, br, diaSemana, fimMes, hoje, inicioMes, inicioSemana, nomesCurtos, range } from "@/lib/escala";
import { Card, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/Auth";
import { ExcluirOfertaBtn, podeExcluirOferta } from "@/components/escala/ExcluirOferta";
import { XCel, xDe } from "@/components/escala/Exclusoes";
import { PendentesBanner, celulasPend, usePendentes } from "@/components/escala/Pendentes";

function Indicador({ ps, id }) {
  if (!ps.length || ps[0].necessario == null) return null;
  const nec = ps[0].necessario, ok = ps.filter((p) => p.corretor_id).length, mot = ps.find((p) => p.excecao_motivo)?.excecao_motivo;
  const cor = nec === "TODOS" ? "bg-primary/15 text-primary" : ok >= nec ? "bg-emerald-100 text-emerald-800" : ok > 0 ? "bg-amber-100 text-amber-800" : "bg-red-100 text-red-700";
  return <p className="mb-1 flex items-center gap-1 text-[10px] font-bold" data-testid={`grade-ind-${id}`}><span className={`rounded px-1 ${cor}`}>{nec === "TODOS" ? `TODOS (${ok})` : `${ok}/${nec}`}</span>{mot && <span title={mot} data-testid={`grade-exc-${id}`}><Info className="h-3 w-3 text-amber-600" /></span>}</p>;
}

function ListaGeral({ pls, meu, xs = [] }) {
  const linhas = [...pls, ...xs.map((c) => ({ ...c, id: `x-${c.local_id}-${c.periodo_id}-${c.data}`, x: true }))].sort((a, b) => a.data.localeCompare(b.data) || a.inicio.localeCompare(b.inicio) || a.local_nome.localeCompare(b.local_nome));
  return (
    <table className="w-full text-sm" data-testid="geral-lista"><thead><tr className="text-left text-xs uppercase text-muted-foreground"><th className="p-1">Data</th><th className="p-1">Local</th><th className="p-1">Turno</th><th className="p-1">Corretor</th></tr></thead>
      <tbody>{linhas.map((p) => <tr key={p.id} className={`border-t ${p.corretor_id && p.corretor_id === meu ? "bg-amber-50 font-semibold" : ""}`}><td className="p-1">{diaSemana(p.data)} {br(p.data)}</td><td className="p-1">{p.local_nome}</td><td className="p-1">{p.periodo_nome} {p.inicio}–{p.fim}</td><td className="p-1">{p.x ? <XCel c={p} testid={`lista-x-${p.id}`} /> : p.corretor_nome || (p.vago_confirmado ? <span className="font-semibold text-stone-600" title={p.motivo_vago || undefined} data-testid={`lista-vago-x-${p.id}`}>--X--</span> : <span className="font-semibold text-red-700" data-testid={`lista-vago-${p.id}`}>--X--</span>)}</td></tr>)}</tbody></table>
  );
}

function useOfertas() {
  const { user } = useAuth();
  const [m, setM] = useState({});
  const ok = podeExcluirOferta(user);
  const load = () => ok && api.get("/escala/trocas").then((r) => setM(Object.fromEntries(r.data.filter((t) => ["pendente", "aguardando_gerente"].includes(t.status) && t.tipo !== "vaga").map((t) => [t.plantao_id, t])))).catch(() => {});
  useEffect(() => { load(); }, [ok]); // eslint-disable-line
  return [m, load];
}

export function Grade({ plantoes, dias, onDrop, onCell, gerenciar, meu, exclusoes = [], pend = {} }) {
  const [ofertas, recarregar] = useOfertas();
  const curto = nomesCurtos(plantoes.flatMap((p) => [p.corretor_nome, p.ausente_nome]));
  const todas = [...plantoes, ...exclusoes.filter((c) => dias.includes(c.data))];
  const locais = [...new Map(todas.map((p) => [p.local_id, p.local_nome])).entries()].sort((a, b) => a[1].localeCompare(b[1], "pt", { sensitivity: "base" }));
  const pers = (lid) => [...new Map(todas.filter((p) => p.local_id === lid).sort((a, b) => a.inicio.localeCompare(b.inicio)).map((p) => [p.periodo_id, `${p.periodo_nome} ${p.inicio}–${p.fim}`])).entries()];
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-xs" data-testid="escala-grade">
        <thead><tr><th className="sticky left-0 bg-card p-2 text-left">Local / período</th>{dias.map((d) => <th key={d} className={`p-2 text-center ${d === hoje() ? "text-primary" : ""}`}>{diaSemana(d)}<br />{br(d).slice(0, 5)}</th>)}</tr></thead>
        <tbody>
          {locais.map(([lid, ln]) => pers(lid).map(([pid, pn], i) => (
            <tr key={lid + pid} className="border-t">
              <td className="sticky left-0 bg-card p-2 align-top">{i === 0 && <b className="block">{ln}</b>}<span className="text-muted-foreground">{pn}</span></td>
              {dias.map((d) => (
                <td key={d} className="min-w-[96px] p-1 align-top">
                  {xDe(exclusoes, d, lid, pid) && <XCel c={xDe(exclusoes, d, lid, pid)} testid={`grade-x-${lid}-${pid}-${d}`} />}
                  <Indicador ps={plantoes.filter((p) => p.data === d && p.local_id === lid && p.periodo_id === pid)} id={`${lid}-${pid}-${d}`} />
                  {plantoes.filter((p) => p.data === d && p.local_id === lid && p.periodo_id === pid).map((p) => (
                    <div key={p.id} draggable={gerenciar && !!p.corretor_id} data-testid={`grade-pl-${p.id}`}
                      onDragStart={(e) => e.dataTransfer.setData("text/plain", p.id)} onDragOver={(e) => gerenciar && e.preventDefault()}
                      onDrop={(e) => { e.preventDefault(); const a = e.dataTransfer.getData("text/plain"); if (a && a !== p.id) onDrop?.(a, p.id); }}
                      onClick={() => onCell?.(p)}
                      className={`mb-1 rounded-md px-1.5 py-1 font-semibold ${p.corretor_id ? "bg-primary/10 text-foreground" : "border border-dashed border-red-400 bg-red-50 text-red-700"} ${gerenciar ? "cursor-pointer" : ""}`}>
                      <span title={p.corretor_nome || undefined} className={meu && p.corretor_id === meu ? "rounded bg-amber-200 px-1 font-bold text-amber-900" : ""} data-testid={meu && p.corretor_id === meu ? `grade-meu-${p.id}` : undefined}>{curto(p.corretor_nome) || (p.ausente_nome && !p.vago_confirmado ? `--X-- (${curto(p.ausente_nome)})` : "--X--")}</span>
                      {ofertas[p.id] && <div className="mt-1 space-y-1" data-testid={`grade-ofertado-${p.id}`}><span className="block rounded bg-amber-100 px-1 text-[9px] font-bold text-amber-900">OFERTADO</span><ExcluirOfertaBtn tid={ofertas[p.id].id} onDone={recarregar} testid={`grade-excluir-oferta-${p.id}`} /></div>}
                    </div>
                  ))}
                  {(() => { const ps = plantoes.filter((p) => p.data === d && p.local_id === lid && p.periodo_id === pid); const nec = ps[0]?.necessario; const f = ps.length && nec !== "TODOS" && nec != null ? Number(nec) - ps.length : 0;
                    return f > 0 && Array.from({ length: f }, (_, k) => <div key={k} className="mb-1 rounded-md border border-dashed border-red-500 bg-red-50 px-1.5 py-1 text-[10px] font-bold text-red-700" title="A quantidade do local mudou depois da geração" data-testid={`grade-falta-${lid}-${pid}-${d}-${k}`}>{k < (pend[`${d}|${lid}|${pid}`] || 0) ? <>VAGA PREENCHIDA NAS ALTERAÇÕES PENDENTES<span className="block font-normal">aguardando o Gerente Administrativo aplicar</span></> : <>VAGA ABERTA – PREENCHER MANUALMENTE<span className="block font-normal">quantidade mudou depois da geração</span></>}</div>); })()}
                </td>
              ))}
            </tr>
          )))}
        </tbody>
      </table>
    </div>
  );
}

export default function EscalaGeral() {
  const { user, can } = useAuth();
  const [vis, setVis] = useState("semana");
  const [ref, setRef] = useState(() => new URLSearchParams(window.location.search).get("data") || hoje());
  const [meus, setMeus] = useState(false);
  const [f, setF] = useState({ local_id: "", corretor_id: "", periodo_id: "" });
  const [pls, setPls] = useState([]);
  const [locais, setLocais] = useState([]);
  const [cors, setCors] = useState([]);
  const box = useRef(null);
  const base = vis === "dia" ? ref : vis === "semana" ? inicioSemana(ref) : inicioMes(ref);
  const fim = vis === "dia" ? ref : vis === "semana" ? addDays(base, 6) : fimMes(base);
  const ini = base < hoje() && hoje() <= fim ? hoje() : base; // período atual: do dia de hoje em diante
  useEffect(() => { const t = setInterval(() => setF((x) => ({ ...x })), 60000); return () => clearInterval(t); }, []);
  useEffect(() => { api.get("/plantao-locais").then((r) => setLocais(r.data)); api.get("/escala/corretores").then((r) => setCors(r.data)); }, []);
  useEffect(() => { api.get("/escala/geral", { params: { inicio: ini, fim, ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) } }).then((r) => setPls(r.data)); }, [ini, fim, f]);
  const [xs0, setXs] = useState([]);
  useEffect(() => { api.get("/local-exclusoes/celulas", { params: { inicio: ini, fim, ...(f.local_id ? { local_id: f.local_id } : {}) } }).then((r) => setXs(r.data)).catch(() => setXs([])); }, [ini, fim, f.local_id]);
  const xs = f.corretor_id || meus ? [] : xs0.filter((c) => !f.periodo_id || c.periodo_id === f.periodo_id);
  const nav = (n) => setRef(vis === "dia" ? addDays(base, n) : vis === "semana" ? addDays(base, 7 * n) : (() => { const d = new Date(base + "T00:00"); d.setMonth(d.getMonth() + n); return d.toISOString().slice(0, 10); })());
  const img = async () => { const url = await toPng(box.current, { cacheBust: true, pixelRatio: 2, backgroundColor: "#fff" }); const a = document.createElement("a"); a.href = url; a.download = `escala_${ini}_${fim}.png`; a.click(); };
  const pdf = () => openBlob(`/escala/geral.pdf?inicio=${ini}&fim=${fim}${f.local_id ? `&local_id=${f.local_id}` : ""}${f.corretor_id ? `&corretor_id=${f.corretor_id}` : ""}${f.periodo_id ? `&periodo_id=${f.periodo_id}` : ""}`, `escala_${ini}_${fim}.pdf`);
  const lc = locais.find((x) => x.id === f.local_id);
  const [salvas, setSalvas] = useState([]);
  const podeEditar = can("escala.gerenciar") || can("escala.montar");
  useEffect(() => { if (podeEditar) api.get("/escalas-salvas").then((r) => setSalvas(r.data)).catch(() => {}); }, [podeEditar]);
  const ids = [...new Set(pls.map((p) => p.escala_id))];
  const daqui = salvas.filter((e) => e.status === "publicada" && ids.includes(e.id));
  const [pend, loadPend] = usePendentes(podeEditar);
  return (
    <div className="space-y-4" data-testid="escala-geral">
      {podeEditar && <PendentesBanner lista={pend} onAplicado={() => { loadPend(); setF((x) => ({ ...x })); }} />}
      {podeEditar && daqui.length > 0 && <Card className="flex flex-wrap items-center gap-2 p-3" data-testid="geral-editar-lista">
        <span className="text-sm font-semibold">Escalas neste período:</span>
        {daqui.map((e) => <Button key={e.id} size="sm" variant="outline" onClick={() => { window.location.href = `/escala?aba=montar&editar=${e.id}&st=publicada`; }} data-testid={`geral-editar-${e.id}`}>Editar {e.nome}</Button>)}
      </Card>}
      <Card className="flex flex-wrap items-end gap-3 p-4">
        <div className="flex gap-1 rounded-lg border p-1">{[["dia", "Dia"], ["semana", "Semanal"], ["mes", "Mensal"], ["lista", "Lista"]].map(([v, l]) => <Button key={v} size="sm" variant={vis === v ? "default" : "ghost"} onClick={() => setVis(v)} data-testid={`geral-vis-${v}`}>{l}</Button>)}</div>
        <Button size="sm" variant="outline" onClick={() => setRef(hoje())} data-testid="geral-hoje">Hoje</Button>
        {!can("escala.gerenciar") && can("escala.ver") && <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={meus} onChange={(e) => setMeus(e.target.checked)} data-testid="geral-somente-meus" />Ver somente os meus plantões</label>}
        <div className="flex items-center gap-1"><Button size="icon" variant="outline" onClick={() => nav(-1)} data-testid="geral-ant"><ChevronLeft className="h-4 w-4" /></Button>
          <span className="min-w-[170px] text-center text-sm font-semibold" data-testid="geral-intervalo">{br(ini)} a {br(fim)}</span>
          <Button size="icon" variant="outline" onClick={() => nav(1)} data-testid="geral-prox"><ChevronRight className="h-4 w-4" /></Button></div>
        <NativeSelect label="Local" value={f.local_id} onChange={(v) => setF({ ...f, local_id: v, periodo_id: "" })} options={locais.map((x) => ({ value: x.id, label: x.nome }))} placeholder="Todos" testid="geral-f-local" className="w-48" />
        {lc && <NativeSelect label="Período" value={f.periodo_id} onChange={(v) => setF({ ...f, periodo_id: v })} options={lc.periodos.map((x) => ({ value: x.id, label: x.nome }))} placeholder="Todos" testid="geral-f-periodo" className="w-36" />}
        <NativeSelect label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((x) => ({ value: x.id, label: x.name }))} placeholder="Todos" testid="geral-f-corretor" className="w-48" />
        <div className="ml-auto flex gap-2"><Button variant="outline" size="icon" className="justify-center" onClick={pdf} title="PDF" aria-label="PDF" data-testid="geral-pdf"><FileDown className="h-4 w-4" /></Button><Button variant="outline" size="icon" className="justify-center" onClick={img} title="Imagem" aria-label="Imagem" data-testid="geral-img"><ImageDown className="h-4 w-4" /></Button></div>
      </Card>
      <div ref={box} className="rounded-xl border bg-card p-3">
        <p className="mb-2 font-display text-lg font-bold">Escala de plantões — {br(ini)} a {br(fim)}</p>
        {pls.length || xs.length ? (vis === "lista" ? <ListaGeral xs={xs} pls={vis === "lista" && meus ? pls.filter((p) => p.corretor_id === user.id) : pls} meu={user.id} /> : <Grade exclusoes={xs} plantoes={meus ? pls.filter((p) => p.corretor_id === user.id) : pls} dias={range(ini, fim)} meu={user.id} pend={celulasPend(pend)} />) : <p className="p-6 text-center text-sm text-muted-foreground" data-testid="geral-vazia">Nenhum plantão publicado neste período.</p>}
      </div>
    </div>
  );
}
