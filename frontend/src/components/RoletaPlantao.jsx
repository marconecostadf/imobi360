import { useEffect, useState } from "react";
import { toast } from "sonner";
import { CalendarClock, CheckCircle2, UserMinus, UserPlus, Undo2, LogOut, MapPinCheck } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Card, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";

const hora = (s) => (s ? new Date(s).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "");

function Confirmacao({ p, onDone }) {
  const [part, setPart] = useState(() => p.participantes.map((x) => x.user_id));
  const [inc, setInc] = useState([]);
  const [cors, setCors] = useState([]);
  const [novo, setNovo] = useState("");
  useEffect(() => { api.get("/leads-corretores").then((r) => setCors(r.data)).catch(() => {}); }, []);
  const lista = [...p.escalados.map((e) => ({ ...e, origem: "Escala" })), ...p.participantes.filter((x) => x.origem !== "Escala"), ...inc.map((id) => ({ user_id: id, nome: cors.find((c) => c.id === id)?.name, origem: "Incluído agora" }))];
  const tog = (id) => setPart((x) => (x.includes(id) ? x.filter((y) => y !== id) : [...x, id]));
  const confirmar = async () => {
    try { await api.post(`/roletas/${p.id}/plantao/confirmar`, { participando: part, incluir: inc }); toast.success("Roleta do Plantão confirmada"); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  const ids = lista.map((x) => x.user_id);
  return (
    <div className="space-y-2 rounded-xl border-2 border-amber-300 bg-amber-50/60 p-3" data-testid="plantao-confirmacao">
      <p className="text-sm font-semibold">Confirme os corretores da Roleta do Plantão</p>
      {lista.map((x) => (
        <div key={x.user_id} className="flex items-center justify-between gap-2 rounded-lg bg-card px-2 py-1.5 text-sm" data-testid={`plantao-conf-${x.user_id}`}>
          <span>{x.nome} <span className="text-[11px] text-muted-foreground">{x.origem}</span></span>
          <div className="flex gap-1">
            <button onClick={() => !part.includes(x.user_id) && tog(x.user_id)} data-testid={`plantao-conf-sim-${x.user_id}`} className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${part.includes(x.user_id) ? "bg-emerald-600 text-white" : ""}`}>Participando</button>
            <button onClick={() => part.includes(x.user_id) && tog(x.user_id)} data-testid={`plantao-conf-nao-${x.user_id}`} className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${!part.includes(x.user_id) ? "bg-stone-600 text-white" : ""}`}>Não participando</button>
          </div>
        </div>
      ))}
      <div className="flex items-end gap-2">
        <NativeSelect className="w-64" label="Incluir outro corretor" value={novo} onChange={setNovo} placeholder="Escolha…" options={cors.filter((c) => !ids.includes(c.id)).map((c) => ({ value: c.id, label: c.name }))} testid="plantao-conf-incluir-select" />
        <Button size="sm" variant="outline" disabled={!novo} onClick={() => { setInc([...inc, novo]); setPart([...part, novo]); setNovo(""); }} data-testid="plantao-conf-incluir"><UserPlus className="mr-1 h-4 w-4" />Incluir</Button>
      </div>
      <Button onClick={confirmar} data-testid="plantao-confirmar-btn"><CheckCircle2 className="mr-1 h-4 w-4" />Confirmar roleta</Button>
    </div>
  );
}

export function PainelPlantao({ id }) {
  const [p, setP] = useState(null);
  const [cors, setCors] = useState([]);
  const [incluir, setIncluir] = useState("");
  const [conf, setConf] = useState(false);
  const load = () => api.get(`/roletas/${id}/plantao`).then((r) => setP(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); api.get("/leads-corretores").then((r) => setCors(r.data)).catch(() => {}); const t = setInterval(load, 30000); return () => clearInterval(t); }, [id]); // eslint-disable-line
  if (!p) return null;
  // SDR/gerente marca que o corretor saiu do plantão (o mesmo que o "Sair do plantão" do corretor) ou desfaz
  const plantao = async (x, sair) => {
    let motivo = "";
    if (sair) { motivo = window.prompt(`${x.nome} saiu do plantão? Ele sai da roleta e não recebe mais leads do plantão até voltar.\n\nMotivo (opcional):`, ""); if (motivo === null) return; }
    else if (!window.confirm(`${x.nome} voltou ao plantão? Ele entra de novo no fim da roleta.`)) return;
    try { await api.post(`/plantao/corretor/${x.user_id}/${sair ? "sair" : "voltar"}`, sair ? { motivo } : {}); toast.success(sair ? `${x.nome} saiu do plantão e da roleta` : `${x.nome} voltou ao plantão`); window.dispatchEvent(new Event("presenca-changed")); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const ajuste = async (user_id, acao) => {
    const motivo = acao === "retirar" || acao === "incluir" ? window.prompt("Motivo (opcional)") : "";
    if (motivo === null) return;
    try { await api.post(`/roletas/${id}/plantao/ajuste`, { user_id, acao, motivo: motivo || "" }); toast.success("Ajuste registrado (vale só neste turno)"); setIncluir(""); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const naRoleta = [...p.participantes.map((x) => x.user_id), ...p.retirados.map((x) => x.user_id)];
  return (
    <Card className="space-y-4 p-4" data-testid="plantao-painel">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="flex items-center gap-2 font-display text-lg font-semibold"><CalendarClock className="h-5 w-5" />Roleta do Plantão</h3>
        <span className="text-sm" data-testid="plantao-turno">{p.turno ? `Hoje ${p.turno.data.split("-").reverse().join("/")} · turno ${p.turno.inicio}–${p.turno.fim}` : "Fora do horário de plantão — sem participantes"}</span>
        {p.turno && (p.confirmacao
          ? <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800" data-testid="plantao-selo">Confirmada por {p.confirmacao.por} às {hora(p.confirmacao.em)}</span>
          : <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900" data-testid="plantao-selo">Pendente de confirmação</span>)}
        {p.produto_nome && <span className="rounded-full bg-secondary px-2 py-0.5 text-xs">{p.produto_nome}</span>}
        {p.modo === "direta" && <span className="rounded-full bg-sky-100 px-2 py-0.5 text-xs font-semibold text-sky-900" data-testid="plantao-modo-direta">Só 1 corretor no plantão: sem roleta, atribuição direta</span>}
        <span className="text-xs text-muted-foreground">Aguardando distribuição: <b data-testid="plantao-fila">{p.fila}</b></span>
      </div>
      {p.turno && <p className="text-sm">{p.modo === "direta" ? <>Leads vão direto para: <b data-testid="plantao-proximo">{p.participantes[0]?.nome || "—"}</b></> : <><b data-testid="plantao-forma">{p.forma === "aleatoria" ? "Aleatória" : "Sequencial"}</b> · rodada <b data-testid="plantao-rodada">{p.rodada}</b> · {p.forma === "aleatoria" ? <>sorteio entre: <b data-testid="plantao-proximo">{(p.sorteio_entre || []).join(", ") || "—"}</b></> : <>próximo a receber: <b data-testid="plantao-proximo">{p.proximo || "—"}</b></>} · faltam: {(p.faltam || []).join(", ") || "ninguém"}</>}</p>}
      {p.turno && <div className="overflow-x-auto"><table className="w-full text-sm">
        <thead className="text-left text-xs uppercase text-muted-foreground"><tr>{["Fila", "Corretor", "Origem", "Local", "Recebidos no turno", ""].map((h) => <th key={h} className="px-2 py-1">{h}</th>)}</tr></thead>
        <tbody>{p.participantes.map((x) => (
          <tr key={x.user_id} className={`border-t ${x.posicao === 1 ? "bg-emerald-50 font-semibold" : ""}`} data-testid={`plantao-part-${x.user_id}`}>
            <td className="px-2 py-1.5 tabular">{x.posicao}º</td><td className="px-2 py-1.5">{x.recebeu_rodada && <span className="mr-1 text-emerald-700" data-testid={`plantao-recebeu-${x.user_id}`}>✓</span>}{x.nome}{x.fora_notificacoes && <span className="ml-2 rounded-full bg-red-100 px-2 text-[10px] font-semibold text-red-800" data-testid={`plantao-fora-notif-${x.user_id}`}>Fora – notificações desligadas</span>}</td><td className="px-2 py-1.5 text-xs">{x.origem}</td><td className="px-2 py-1.5 text-xs">{x.local || "—"}</td>
            <td className="px-2 py-1.5 tabular" data-testid={`plantao-recebidos-${x.user_id}`}>{x.recebidos}</td>
            <td className="px-2 py-1.5"><div className="flex flex-wrap gap-1"><Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => ajuste(x.user_id, "retirar")} data-testid={`plantao-retirar-${x.user_id}`}><UserMinus className="mr-1 h-3 w-3" />Retirar neste turno</Button>
              {x.plantao?.estado === "presente" && <Button size="sm" variant="ghost" className="h-7 text-xs text-red-700" onClick={() => plantao(x, true)} data-testid={`plantao-sair-plantao-${x.user_id}`}><LogOut className="mr-1 h-3 w-3" />Sair do plantão</Button>}</div></td>
          </tr>
        ))}
        {p.escalados.filter((e) => e.saiu && !naRoleta.includes(e.user_id)).map((e) => (
          <tr key={e.user_id} className="border-t bg-orange-50/60 text-muted-foreground" data-testid={`plantao-saiu-${e.user_id}`}>
            <td className="px-2 py-1.5">—</td><td className="px-2 py-1.5">{e.nome} <span className="ml-1 rounded-full bg-orange-100 px-2 text-[11px] font-semibold text-orange-900">saiu do plantão às {e.saiu}</span></td>
            <td className="px-2 py-1.5">Escala · fora da roleta</td><td className="px-2 py-1.5">{e.local}</td><td className="px-2 py-1.5">—</td>
            <td className="px-2 py-1.5"><Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => plantao(e, false)} data-testid={`plantao-voltar-plantao-${e.user_id}`}><MapPinCheck className="mr-1 h-3 w-3" />Voltar ao plantão</Button></td>
          </tr>))}
        {p.escalados.filter((e) => !e.presenca && !e.saiu && !naRoleta.includes(e.user_id)).map((e) => (
          <tr key={e.user_id} className="border-t bg-amber-50/60 text-muted-foreground" data-testid={`plantao-sem-presenca-${e.user_id}`}>
            <td className="px-2 py-1.5">—</td><td className="px-2 py-1.5">{e.nome} <span className="ml-1 rounded-full bg-amber-100 px-2 text-[11px] font-semibold text-amber-900">aguardando confirmação</span></td>
            <td className="px-2 py-1.5">Escala · sem "Estou no plantão"</td><td className="px-2 py-1.5">{e.local}</td><td className="px-2 py-1.5">—</td>
            <td className="px-2 py-1.5"><Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => ajuste(e.user_id, "incluir")} data-testid={`plantao-incluir-sem-presenca-${e.user_id}`}><UserPlus className="mr-1 h-3 w-3" />Incluir mesmo assim</Button></td>
          </tr>))}
        {!p.participantes.length && !p.escalados.some((e) => !e.presenca && !naRoleta.includes(e.user_id)) && <tr><td colSpan={6} className="p-4 text-center text-muted-foreground">Ninguém participando agora.</td></tr>}</tbody>
      </table></div>}
      {p.retirados.length > 0 && <div data-testid="plantao-retirados"><p className="mb-1 text-xs font-semibold uppercase text-muted-foreground">Retirados no turno</p>
        {p.retirados.map((x) => <div key={x.user_id} className="flex items-center gap-2 text-sm" data-testid={`plantao-retirado-${x.user_id}`}>{x.nome} <span className="text-xs text-muted-foreground">por {x.por} às {hora(x.em)}{x.motivo ? ` · ${x.motivo}` : ""}</span>
          <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => ajuste(x.user_id, "restaurar")} data-testid={`plantao-restaurar-${x.user_id}`}><Undo2 className="mr-1 h-3 w-3" />Voltar</Button></div>)}</div>}
      {p.turno && <div className="flex flex-wrap items-end gap-2">
        <NativeSelect className="w-64" label="Incluir corretor neste turno (fora da escala)" value={incluir} onChange={setIncluir} placeholder="Escolha…" options={cors.filter((c) => !naRoleta.includes(c.id)).map((c) => ({ value: c.id, label: c.name }))} testid="plantao-incluir-select" />
        <Button size="sm" variant="outline" disabled={!incluir} onClick={() => ajuste(incluir, "incluir")} data-testid="plantao-incluir-btn"><UserPlus className="mr-1 h-4 w-4" />Incluir</Button>
        <Button size="sm" variant={p.confirmacao ? "ghost" : "default"} onClick={() => setConf(!conf)} data-testid="plantao-abrir-confirmacao">{p.confirmacao ? "Refazer confirmação" : "Confirmar participantes"}</Button>
      </div>}
      {conf && p.turno && <Confirmacao p={p} onDone={() => { setConf(false); load(); }} />}
      {p.ajustes.length > 0 && <details><summary className="cursor-pointer text-sm font-semibold">Ajustes do turno</summary>
        <ol className="mt-2 space-y-1 border-l pl-4 text-xs" data-testid="plantao-ajustes">{[...p.ajustes].reverse().map((a, i) => <li key={i}><span className="text-muted-foreground">{fmtDateTime(a.em)} · {a.por}:</span> {a.descricao}</li>)}</ol></details>}
      <p className="text-xs text-muted-foreground">Só entra na roleta quem está na escala publicada E tocou em "Estou no plantão" (ou foi incluído aqui). Ajustes valem só para este turno; no próximo a roleta volta a seguir a escala. Sem confirmação, o pedido é reenviado uma vez após {p.reenvio_min} min.</p>
    </Card>
  );
}

/** Corretor: só vê se está participando da Roleta do Plantão no turno atual. */
export function MinhaRoletaPlantao() {
  const [d, setD] = useState(null);
  useEffect(() => { const l = () => api.get("/roleta-plantao/minha").then((r) => setD(r.data)).catch(() => {}); l(); window.addEventListener("presenca-changed", l); return () => window.removeEventListener("presenca-changed", l); }, []);
  if (!d?.roletas?.length) return null;
  const t = d.roletas.find((x) => x.turno)?.turno;
  return (
    <Card className={`mb-6 flex items-center gap-3 p-4 ${d.participando ? "border-emerald-300 bg-emerald-50" : ""}`} data-testid="minha-roleta-plantao">
      <CalendarClock className="h-5 w-5 text-primary" />
      <p className="text-sm">Roleta do Plantão: <b data-testid="minha-roleta-plantao-status">{d.participando ? "você está participando" : "você não está participando"}</b>{t ? ` · turno ${t.inicio}–${t.fim}` : " · fora do horário de plantão"}</p>
    </Card>
  );
}
