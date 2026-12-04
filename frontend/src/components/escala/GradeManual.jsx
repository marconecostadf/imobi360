import { useEffect, useMemo, useState } from "react";
import { XCel, xDe } from "@/components/escala/Exclusoes";
import { toast } from "sonner";
import { Ban, CalendarOff, CheckCircle2, Eraser, Repeat, UserPlus, Wand2, X } from "lucide-react";
import { Substituir } from "@/components/escala/Substituir";
import { api } from "@/lib/api";
import { pedirMotivo } from "@/components/escala/Vagas";
import { descIndisp, indisponivel, bateData, turnoPer } from "@/lib/indisp";
import { br, DIAS, range } from "@/lib/escala";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { erroEscala } from "@/components/escala/ErroEscala";

// Montagem manual: dias nas colunas, locais/turnos nas linhas. Arraste o corretor para a célula,
// ou selecione várias células e use a barra de ações. Espelho: mobile/src/components/escala/GradeManual.tsx
const k = (d, l, p) => `${d}|${l}|${p}`;
const wd = (d) => new Date(`${d}T12:00:00`).getDay();

function useCelulas(esc) {
  return useMemo(() => {
    const m = {};
    (esc.plantoes || []).forEach((p) => { (m[k(p.data, p.local_id, p.periodo_id)] ||= []).push(p); });
    Object.values(m).forEach((ps) => ps.sort((a, b) => a.vaga - b.vaga));
    return m;
  }, [esc.plantoes]);
}

const semDe = (esc, d, l, p) => (esc.sem_plantao || []).find((s) => s.data === d && s.local_id === l && (!s.periodo_id || s.periodo_id === p));

function Chip({ p, acima, onTirar, onSubst, editavel }) {
  return (
    <span draggable={editavel} onDragStart={(e) => e.dataTransfer.setData("text/plain", JSON.stringify({ uid: p.corretor_id, de: p.id }))}
      className={`group inline-flex max-w-full cursor-grab items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-semibold ${acima ? "bg-sky-600 text-white" : "bg-emerald-100 text-emerald-900"}`}
      title={acima ? "Acima da quantidade configurada" : p.corretor_nome} data-testid={`gm-chip-${p.id}`}>
      <span className="truncate">{p.corretor_nome}</span>
      {editavel && onSubst && <button type="button" onClick={(e) => { e.stopPropagation(); onSubst(p); }} className="opacity-60 hover:opacity-100" aria-label="Substituir" title="Substituir" data-testid={`gm-substituir-${p.id}`}><Repeat className="h-3 w-3" /></button>}
      {editavel && <button type="button" onClick={(e) => { e.stopPropagation(); onTirar(p.id); }} className="opacity-60 hover:opacity-100" aria-label="Retirar" title="Retirar" data-testid={`gm-tirar-${p.id}`}><X className="h-3 w-3" /></button>}
    </span>
  );
}

function Celula({ esc, d, lc, per, ps, sel, hl, onToggle, onDrop, onTirar, onSubst, editavel, avisos, onPreencher }) {
  const x = xDe(esc.exclusoes, d, lc.id, per.id);
  if (x) return <td className="border bg-muted/50 p-1 align-middle" data-testid={`gm-cel-${k(d, lc.id, per.id)}`}><XCel c={x} testid={`gm-x-${k(d, lc.id, per.id)}`} /></td>;
  const sem = semDe(esc, d, lc.id, per.id);
  const ativo = ps.length || (lc.dias || []).includes(wd(d));
  if (!ativo && !sem) return <td className="border bg-muted/30 text-center text-[10px] text-muted-foreground">—</td>;
  const nec = ps[0]?.necessario;
  const n = ps.filter((p) => p.corretor_id).length;
  const falta = nec !== "TODOS" && nec != null && n < Number(nec);
  const key = k(d, lc.id, per.id);
  const acimaQ = nec !== "TODOS" && nec != null && n > Number(nec);
  const vz = ps.filter((p) => !p.corretor_id);
  const confirmado = falta && vz.length > 0 && vz.every((p) => p.vago_confirmado);
  const vagaAberta = falta && !confirmado && vz.length > 0;
  const qb = ps.flatMap((p) => (p.quebras || []).map((q) => `${p.corretor_nome || ""}: ${q.regra} — motivo: ${q.motivo}${q.origem === "gerador" ? " (gerador automático)" : q.por ? ` (${q.por})` : ""}`));
  const cls = sem ? "bg-stone-200" : confirmado ? "bg-stone-100" : vagaAberta ? "bg-red-100 ring-1 ring-inset ring-red-400" : !falta ? (acimaQ ? "bg-sky-50" : "bg-emerald-50") : n === 0 ? "bg-red-50" : "bg-amber-50";
  return (
    <td onClick={() => editavel && onToggle(key)} onDragOver={(e) => editavel && !sem && e.preventDefault()}
      onDrop={(e) => { e.preventDefault(); try { onDrop(JSON.parse(e.dataTransfer.getData("text/plain")), { data: d, local_id: lc.id, periodo_id: per.id }); } catch { /* nada */ } }}
      className={`min-w-[120px] cursor-pointer border p-1 align-top transition-colors ${cls} ${sel ? "ring-2 ring-inset ring-primary" : ""} ${hl === key ? "outline outline-2 outline-amber-500" : ""}`} data-testid={`gm-cel-${key}`}>
      {sem ? <p className="text-[10px] font-semibold text-stone-700" data-testid={`gm-sem-${key}`}><Ban className="mr-0.5 inline h-3 w-3" />Sem plantão{sem.motivo ? ` – ${sem.motivo}` : ""}</p> : (
        <>
          <div className="flex flex-wrap gap-0.5">{ps.filter((p) => p.corretor_id).map((p, i) => <Chip key={p.id} p={p} acima={nec !== "TODOS" && nec != null && i >= Number(nec)} onTirar={onTirar} onSubst={onSubst} editavel={editavel} />)}</div>
          {avisos?.length > 0 && <p className="mt-0.5 text-[10px] font-semibold text-amber-700" title={avisos.join("\n")} data-testid={`gm-aviso-${key}`}>⚠ {avisos[0]}{avisos.length > 1 ? ` (+${avisos.length - 1})` : ""}</p>}
          {qb.length > 0 && <p className="mt-0.5 cursor-help text-[10px] font-semibold text-orange-700" title={qb.join("\n")} onClick={(e) => { e.stopPropagation(); window.alert(qb.join("\n")); }} data-testid={`gm-quebra-${key}`}>⚠ {qb.length} regra(s) quebrada(s)</p>}
          {vagaAberta && <><span className="mt-0.5 inline-block rounded bg-red-700 px-1 text-[9px] font-bold text-white" data-testid={`gm-vaga-aberta-${key}`}>--X--</span>
            {editavel && onPreencher && <button type="button" className="ml-1 text-[10px] font-semibold text-red-800 underline" onClick={(e) => { e.stopPropagation(); onPreencher(vz[0].id); }} data-testid={`gm-preencher-${key}`}>+ Preencher vaga</button>}</>}
          {confirmado && <p className="mt-0.5 text-[10px] font-semibold text-stone-600" title={vz.map((p) => p.motivo_vago).join("; ")} data-testid={`gm-vago-confirmado-${key}`}>--X--</p>}
          <p className={`mt-0.5 text-[10px] ${falta ? "font-bold text-red-700" : "text-muted-foreground"}`} data-testid={`gm-qtd-${key}`}>{nec === "TODOS" ? "TODOS" : `${n}/${nec ?? 0}`}</p>
        </>
      )}
    </td>
  );
}

export function GradeManual({ esc, locais, cors, fora = [], setEsc, hl, editavel = true, onPreencher }) {
  const dias = range(esc.inicio, esc.fim);
  const ls = locais.filter((l) => esc.local_ids.includes(l.id));
  const cel = useCelulas(esc);
  const [sel, setSel] = useState([]);
  const [cor, setCor] = useState("");
  const [busca, setBusca] = useState("");
  const [rs, setRs] = useState([]);
  useEffect(() => { api.get("/escala/restricoes").then((r) => setRs(r.data.filter((x) => x.status === "aprovada"))).catch(() => {}); }, []);
  const doCor = (uid) => rs.filter((r) => r.corretor_id === uid && dias.some((d) => bateData(r, d)));
  const umaCel = sel.length === 1 ? sel[0].split("|") : null;
  const turnoDe = (lid, pid) => { const per = ls.find((l) => l.id === lid)?.periodos.find((p) => p.id === pid); return per ? turnoPer(per) : null; };
  const indCel = (uid) => umaCel && indisponivel(doCor(uid), umaCel[0], umaCel[1], turnoDe(umaCel[1], umaCel[2]));
  const toggle = (key) => setSel((x) => (x.includes(key) ? x.filter((y) => y !== key) : [...x, key]));
  const celulas = (keys) => keys.map((x) => { const [data, local_id, periodo_id] = x.split("|"); return { data, local_id, periodo_id }; });
  const avisar = (rs) => { setAvisos((x) => ({ ...x, ...Object.fromEntries(rs.map((r) => [k(r.data, r.local_id, r.periodo_id), r.erro ? [r.erro] : r.alertas || []])) })); const a = rs.flatMap((r) => (r.erro ? [`${br(r.data)}: ${r.erro}`] : (r.alertas || []).map((m) => `${br(r.data)}: ${m}`))); if (a.length) toast.warning(a.slice(0, 4).join(" · ")); };
  const colocarM = (uid, cs, de, motivo) => colocar(uid, cs, de, true, motivo);
  const colocar = async (uid, cs, de, confirmar = false, motivo = "") => {
    try {
      const { data } = await api.post(`/escalas/${esc.id}/colocar`, { corretor_id: uid, celulas: cs, de_plantao_id: de || null, confirmar, motivo }); setEsc(data.escala);
      const ind = data.resultados.filter((r) => r.code === "indisponivel");
      const ok = data.resultados.filter((r) => r.code !== "indisponivel");
      avisar(ok);
      for (const r of ok.filter((x) => x.plantao_id && x.alertas?.length)) {  // alteração manual que quebra regra: motivo obrigatório (ou desfaz)
        const m = pedirMotivo(`Regra quebrada em ${br(r.data)}: ${r.alertas.join(" · ")}`);
        if (m) await api.post(`/plantoes/${r.plantao_id}/quebra`, { regra: r.alertas.join("; "), motivo: m }).catch((e) => erroEscala(e));
        else {
          setEsc((await api.post(`/plantoes/${r.plantao_id}/retirar`)).data);
          setAvisos((x) => ({ ...x, [k(r.data, r.local_id, r.periodo_id)]: [] }));
          const o = de && esc.plantoes.find((x) => x.id === de);  // movimento desfeito: volta o corretor à célula de origem
          if (o) setEsc((await api.post(`/escalas/${esc.id}/colocar`, { corretor_id: uid, celulas: [{ data: o.data, local_id: o.local_id, periodo_id: o.periodo_id }] })).data.escala);
          toast.info("Alteração desfeita (sem motivo)");
        }
      }
      if (ind.length) { const m = pedirMotivo(`${ind.map((r) => r.erro).join("\n")}\n\nConfirmar como exceção (fica registrado no histórico)?`); if (m) colocarM(uid, ind.map(({ data: d, local_id, periodo_id }) => ({ data: d, local_id, periodo_id })), de, m); }
    } catch (e) { erroEscala(e); }
  };
  const tirar = async (pid) => { try { const p = esc.plantoes.find((x) => x.id === pid); setEsc((await api.post(`/plantoes/${pid}/retirar`)).data); if (p) setAvisos((x) => ({ ...x, [k(p.data, p.local_id, p.periodo_id)]: [] })); } catch (e) { erroEscala(e); } };
  const semPlantao = async (remover = false, motivo = null) => {
    const m = motivo ?? window.prompt("Motivo (ex.: Feriado – Natal)");
    if (!m) return;
    try { setEsc((await api.post(`/escalas/${esc.id}/sem-plantao`, { celulas: celulas(sel), motivo: m, remover })).data); setSel([]); toast.success("Marcado sem plantão"); }
    catch (e) { const d = e.response?.data?.detail; if (d?.code === "confirmar_sem_plantao") { if (window.confirm(d.message)) semPlantao(true, m); } else erroEscala(e); }
  };
  const desmarcar = async () => { try { setEsc((await api.post(`/escalas/${esc.id}/sem-plantao/desmarcar`, { celulas: celulas(sel) })).data); setSel([]); } catch (e) { erroEscala(e); } };
  // Montagem automática: dias/turnos marcados na grade + corretores escolhidos
  const [auto, setAuto] = useState(null);
  const montarAuto = async () => {
    try {
      const { data } = await api.post(`/escalas/${esc.id}/completar`, { celulas: celulas(sel), corretores: auto });
      setEsc(data.escala); setAuto(null); setSel([]);
      toast.success(data.preenchidas ? `${data.preenchidas} vaga(s) montada(s) automaticamente` : "Nenhuma vaga em aberto nos dias/turnos marcados");
    } catch (e) { erroEscala(e); }
  };
  const completar = async () => { try { const { data } = await api.post(`/escalas/${esc.id}/completar`); setEsc(data.escala); toast.success(`${data.preenchidas} vaga(s) completada(s) automaticamente`); } catch (e) { erroEscala(e); } };
  const aberta = (d, l, p) => !semDe(esc, d, l.id, p.id) && !xDe(esc.exclusoes, d, l.id, p.id) && ((cel[k(d, l.id, p.id)] || []).length || (l.dias || []).includes(wd(d)));
  const selDia = (d) => setSel((x) => [...new Set([...x, ...ls.flatMap((l) => l.periodos.filter((p) => aberta(d, l, p)).map((p) => k(d, l.id, p.id)))])]);
  const selTurno = (l, p) => setSel((x) => [...new Set([...x, ...dias.filter((d) => aberta(d, l, p)).map((d) => k(d, l.id, p.id))])]);
  const [avisos, setAvisos] = useState({});
  const [subst, setSubst] = useState(null);
  const lista = cors.filter((c) => !busca || c.name.toLowerCase().includes(busca.toLowerCase()));
  return (
    <div className="grid gap-3 lg:grid-cols-[200px_minmax(0,1fr)]" data-testid="grade-manual">
      {auto && (
        <Dialog open onOpenChange={() => setAuto(null)}><DialogContent className="max-h-[85vh] max-w-md overflow-y-auto" data-testid="gm-auto-dialog">
          <DialogHeader><DialogTitle>Montar automático em {sel.length} dia(s)/turno(s)</DialogTitle></DialogHeader>
          <p className="text-xs text-muted-foreground">As vagas em aberto dos dias e turnos marcados serão distribuídas entre os corretores escolhidos, seguindo as regras da escala. Quem já está escalado continua.</p>
          <div className="flex gap-2 text-xs">
            <button type="button" className="text-primary underline" onClick={() => setAuto(cors.map((c) => c.id))} data-testid="gm-auto-todos">Marcar todos</button>
            <button type="button" className="text-primary underline" onClick={() => setAuto([])} data-testid="gm-auto-nenhum">Desmarcar todos</button>
          </div>
          <div className="max-h-[50vh] space-y-1 overflow-auto rounded border p-2">
            {cors.map((c) => (
              <label key={c.id} className="flex cursor-pointer items-center gap-2 text-sm" data-testid={`gm-auto-cor-${c.id}`}>
                <input type="checkbox" checked={auto.includes(c.id)} onChange={(e) => setAuto((x) => (e.target.checked ? [...x, c.id] : x.filter((y) => y !== c.id)))} />
                {c.name}{doCor(c.id).length > 0 && <CalendarOff className="h-3.5 w-3.5 text-amber-600" />}
              </label>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setAuto(null)}>Cancelar</Button>
            <Button disabled={!auto.length} onClick={montarAuto} data-testid="gm-auto-ok"><Wand2 className="mr-1 h-4 w-4" />Montar com {auto.length} corretor(es)</Button>
          </div>
        </DialogContent></Dialog>
      )}
      {subst && <Substituir p={subst} onClose={() => setSubst(null)} onOk={async () => { setSubst(null); setEsc((await api.get(`/escalas/${esc.id}`)).data); }} />}
      {editavel && (
        <div className="max-h-48 space-y-1 overflow-auto rounded-lg border p-2 lg:max-h-[70vh]" data-testid="gm-corretores">
          <p className="text-[11px] font-bold uppercase text-muted-foreground">Corretores — arraste para a célula</p>
          <input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar" className="h-8 w-full rounded border px-2 text-xs" data-testid="gm-busca" />
          {lista.map((c) => {
            const ind = doCor(c.id), bloq = indCel(c.id);
            return (
              <div key={c.id} draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", JSON.stringify({ uid: c.id }))} onClick={() => setCor(cor === c.id ? "" : c.id)}
                title={bloq ? `Indisponível nesta célula${bloq.motivo ? ` – ${bloq.motivo}` : ""}` : ind.length ? ind.map((r) => `${descIndisp(r)}${r.motivo ? ` – ${r.motivo}` : ""}`).join("\n") : ""}
                className={`cursor-grab rounded border px-2 py-1 text-xs transition-colors ${bloq ? "opacity-40 line-through" : ""} ${cor === c.id ? "border-primary bg-primary text-primary-foreground" : "hover:bg-secondary"}`} data-testid={`gm-cor-${c.id}`}>
                {ind.length > 0 && <CalendarOff className={`mr-1 inline h-3.5 w-3.5 align-text-bottom ${cor === c.id ? "text-white" : "text-amber-600"}`} data-testid={`gm-indisp-${c.id}`} />}
                {c.name} <span className="opacity-70">({(esc.plantoes || []).filter((p) => p.corretor_id === c.id).length})</span>
              </div>
            );
          })}
          {fora.filter((c) => !busca || c.name.toLowerCase().includes(busca.toLowerCase())).map((c) => (
            <div key={c.id} title={`Fora da força de trabalho: ${c.motivo_fora}`} className="cursor-not-allowed rounded border border-dashed bg-muted/40 px-2 py-1 text-xs text-muted-foreground opacity-70" data-testid={`gm-fora-${c.id}`}>
              {c.name}<span className="block text-[10px] leading-tight" data-testid={`gm-fora-motivo-${c.id}`}>{c.motivo_fora}</span>
            </div>
          ))}
        </div>
      )}
      <div className="min-w-0 space-y-2">
        {editavel && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg bg-secondary/50 p-2 text-xs" data-testid="gm-barra">
            <span className="font-semibold" data-testid="gm-sel-qtd">{sel.length} célula(s) selecionada(s)</span>
            <Button size="sm" variant="outline" disabled={!sel.length || !cor} onClick={() => { colocar(cor, celulas(sel)); setSel([]); }} data-testid="gm-colocar-sel"><UserPlus className="mr-1 h-3.5 w-3.5" />Colocar {cors.find((c) => c.id === cor)?.name || "corretor selecionado"}</Button>
            <Button size="sm" variant="outline" disabled={!sel.length} onClick={() => semPlantao()} data-testid="gm-sem-plantao"><Ban className="mr-1 h-3.5 w-3.5" />Marcar sem plantão</Button>
            <Button size="sm" variant="outline" disabled={!sel.length} onClick={desmarcar} data-testid="gm-desmarcar-sem"><CheckCircle2 className="mr-1 h-3.5 w-3.5" />Desmarcar sem plantão</Button>
            <Button size="sm" variant="ghost" disabled={!sel.length} onClick={() => setSel([])} data-testid="gm-limpar-sel"><Eraser className="mr-1 h-3.5 w-3.5" />Limpar seleção</Button>
            <Button size="sm" variant="secondary" disabled={!sel.length} onClick={() => setAuto(cors.map((c) => c.id))} title="Distribui automaticamente as vagas em aberto dos dias/turnos marcados entre os corretores que você escolher" data-testid="gm-montar-auto"><Wand2 className="mr-1 h-3.5 w-3.5" />Montar automático nos marcados</Button>
            <Button size="sm" onClick={completar} data-testid="gm-completar"><Wand2 className="mr-1 h-3.5 w-3.5" />Completar vagas em aberto</Button>
          </div>
        )}
        <div className="overflow-auto rounded-lg border">
          <table className="w-full border-collapse text-xs">
            <thead><tr><th className="sticky left-0 z-10 border bg-background p-1 text-left">Local / turno</th>
              {dias.map((d) => <th key={d} onClick={() => editavel && selDia(d)} className="cursor-pointer border bg-secondary/60 p-1 hover:bg-secondary" title="Selecionar o dia inteiro" data-testid={`gm-dia-${d}`}>{DIAS[wd(d)]} {br(d).slice(0, 5)}</th>)}</tr></thead>
            <tbody>
              {ls.map((l) => [
                <tr key={l.id}><td colSpan={dias.length + 1} className="border bg-emerald-950 px-2 py-1 text-[11px] font-bold uppercase tracking-wide text-amber-50">{l.nome}</td></tr>,
                ...l.periodos.map((p) => (
                  <tr key={`${l.id}-${p.id}`}>
                    <td onClick={() => editavel && selTurno(l, p)} className="sticky left-0 z-10 cursor-pointer whitespace-nowrap border bg-background p-1 font-semibold hover:bg-secondary" title="Selecionar o turno em todos os dias" data-testid={`gm-turno-${l.id}-${p.id}`}>{p.nome}<br /><span className="font-normal text-muted-foreground">{p.inicio}–{p.fim}</span></td>
                    {dias.map((d) => <Celula key={d} esc={esc} d={d} lc={l} per={p} ps={cel[k(d, l.id, p.id)] || []} sel={sel.includes(k(d, l.id, p.id))} hl={hl} editavel={editavel}
                      onToggle={toggle} onDrop={(x, c) => colocar(x.uid, [c], x.de)} onTirar={tirar} onSubst={setSubst} avisos={avisos[k(d, l.id, p.id)]} onPreencher={onPreencher} />)}
                  </tr>
                )),
              ])}
            </tbody>
          </table>
        </div>
        <p className="text-[11px] text-muted-foreground"><span className="mr-1 rounded bg-emerald-50 px-1 ring-1 ring-emerald-200">verde</span>completo · <span className="mx-1 rounded bg-amber-50 px-1 ring-1 ring-amber-200">amarelo</span>incompleto · <span className="mx-1 rounded bg-red-50 px-1 ring-1 ring-red-200">vermelho</span>vazio · <span className="mx-1 rounded bg-sky-600 px-1 text-white">azul</span>acima da quantidade · <span className="mx-1 rounded bg-stone-200 px-1">cinza</span>sem plantão. Clique nas células (ou no dia / turno) para selecionar várias. Com os dias e turnos marcados, use "Montar automático nos marcados" para distribuir entre os corretores escolhidos.</p>
      </div>
    </div>
  );
}

export function ValidacaoPainel({ v, onIr, onAcao }) {
  if (!v) return null;
  const Linha = ({ x, i, pre = x.nivel }) => (
    <div className="flex items-center gap-1">
      <button type="button" onClick={() => onIr(x)} className={`block w-full rounded px-2 py-1 text-left text-xs hover:bg-black/5 ${x.nivel === "erro" ? "text-red-800" : "text-amber-900"}`} data-testid={`validar-${pre}-${i}`}>
        <b>{x.nivel === "erro" ? "ERRO" : x.quebrada ? "REGRA QUEBRADA" : "ALERTA"}</b> · {x.celula ? `${x.celula} · ` : ""}{x.corretor ? `${x.corretor} · ` : ""}{x.motivo}
      </button>
      {onAcao && x.acao?.tipo === "inverter" && <Button size="sm" variant="outline" className="h-6 shrink-0 px-2 text-[10px]" onClick={() => onAcao(x)} data-testid={`validar-inverter-${i}`}>Inverter manhã/tarde</Button>}
      {onAcao && x.tipo === "vaga_aberta" && x.plantao_id && <Button size="sm" className="h-6 shrink-0 bg-red-700 px-2 text-[10px] text-white" onClick={() => onAcao(x)} data-testid={`validar-preencher-${i}`}>Preencher</Button>}
    </div>
  );
  const comuns = v.alertas.filter((x) => !x.quebrada);
  const qb = v.alertas.filter((x) => x.quebrada);
  return (
    <div className={`space-y-1 rounded-lg border-l-4 p-3 ${v.erros.length ? "border-red-500 bg-red-50" : v.alertas.length ? "border-amber-500 bg-amber-50" : "border-emerald-500 bg-emerald-50"}`} data-testid="validar-painel">
      <p className="text-sm font-semibold" data-testid="validar-resumo">{v.erros.length ? `${v.erros.length} erro(s) — corrija antes de publicar` : (v.alertas.length ? "Sem erros — pode publicar (com confirmação dos alertas)" : "Escala validada sem inconsistências")}{v.alertas.length ? ` · ${v.alertas.length} alerta(s)` : ""}</p>
      <div className="max-h-60 overflow-auto">{v.erros.map((x, i) => <Linha key={`e${i}`} x={x} i={i} />)}{comuns.map((x, i) => <Linha key={`a${i}`} x={x} i={i} />)}</div>
      {qb.length > 0 && <div className="max-h-60 overflow-auto border-t pt-1" data-testid="validar-quebradas"><p className="text-xs font-bold uppercase text-orange-800">Regras quebradas ({qb.length})</p>{qb.map((x, i) => <Linha key={`q${i}`} x={x} i={i} pre="quebrada" />)}</div>}
    </div>
  );
}

