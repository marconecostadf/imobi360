import { QuemRecebe } from "@/components/QuemRecebe";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { CalendarClock } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Checkbox } from "@/components/ui/checkbox";
import { Card, NativeSelect } from "@/components/Kit";
import { useAuth } from "@/context/Auth";

// Campo "LIGAR À ESCALA" no editor da roleta (comum): locais, participantes e verificação da escala publicada para hoje
export function LigarEscala({ r, setR, erro }) {
  const { can, user } = useAuth();
  const [locais, setLocais] = useState([]);
  const [ver, setVer] = useState(null);
  const e = r.escala || {};
  const pode = can("roleta.escala") || user?.role === "ADMIN";
  useEffect(() => { if (r.produto_id) api.get("/roletas/escala/locais", { params: { produto_id: r.produto_id } }).then((x) => setLocais(x.data)).catch(() => {}); }, [r.produto_id]);
  const verificar = async (esc) => { try { setVer((await api.post("/roletas/escala/verificar", { produto_id: r.produto_id, locais: esc.locais || [] })).data); } catch (x) { toast.error(errMsg(x)); } };
  const set = (patch) => { const n = { ...e, ...patch }; setR((x) => ({ ...x, escala: n })); if (n.ativo && r.produto_id) verificar(n); else setVer(null); };
  useEffect(() => { if (e.ativo && r.produto_id) verificar(e); }, [r.produto_id]); // eslint-disable-line
  const v = erro || ver;
  return (
    <Card className="space-y-3 p-4" data-testid="roleta-ligar-escala">
      <div className="flex items-center gap-3">
        <CalendarClock className="h-4 w-4" /><span className="text-sm font-semibold">LIGAR À ESCALA</span>
        <Switch checked={!!e.ativo} disabled={!pode || !r.produto_id} onCheckedChange={(x) => set({ ativo: x, participantes: e.participantes || "todos", locais: e.locais || [] })} data-testid="roleta-ligar-escala-switch" />
        <span className="text-xs text-muted-foreground">{e.ativo ? "Ligado: distribui só para quem está de plantão agora" : "Desligado (a roleta funciona como sempre)"}</span>
      </div>
      {e.ativo && <>
        <div><p className="text-xs font-semibold">ESCALA(S)/LOCAL(IS) DE PLANTÃO (vazio = todos os locais do produto)</p>
          <div className="mt-1 flex flex-wrap gap-3">{locais.map((l) => <label key={l.id} className={`flex items-center gap-1 text-xs ${l.do_produto ? "" : "text-muted-foreground"}`}>
            <Checkbox checked={(e.locais || []).includes(l.id)} onCheckedChange={() => set({ locais: (e.locais || []).includes(l.id) ? e.locais.filter((i) => i !== l.id) : [...(e.locais || []), l.id] })} data-testid={`roleta-escala-local-${l.id}`} />{l.nome}{!l.do_produto && " (outro produto)"}</label>)}</div></div>
        <NativeSelect className="w-96" label="Corretores participantes" value={e.participantes || "todos"} onChange={(x) => set({ participantes: x })}
          options={[{ value: "todos", label: "Todos os escalados no plantão" }, { value: "marcados", label: "Somente os escalados que também estão marcados nesta roleta" }]} testid="roleta-escala-participantes" />
        {v && <div className={`rounded-lg p-2 text-sm ${v.ok ? "bg-emerald-50 text-emerald-900" : "bg-red-50 text-red-900"}`} data-testid="roleta-escala-verificacao">
          <p className="font-semibold" data-testid="roleta-escala-msg">{v.mensagem}</p>
          {v.aviso_fim && <p className="text-amber-800" data-testid="roleta-escala-aviso-fim">{v.aviso_fim}</p>}
          {v.aviso_inicio && <p className="text-amber-800" data-testid="roleta-escala-aviso-inicio">{v.aviso_inicio}</p>}
          {(v.nao_do_produto || []).length > 0 && <p className="text-amber-800">Local de outro produto: {v.nao_do_produto.join(", ")} (será pedida confirmação)</p>}
          {!v.ok && <Link to="/escala"><Button size="sm" variant="outline" className="mt-1" data-testid="roleta-escala-ir">Ir para a escala</Button></Link>}
        </div>}
      </>}
    </Card>
  );
}

// Selo + situação do plantão na tela da roleta ligada à escala
export function StatusEscala({ id, tick }) {
  const { can, user } = useAuth();
  const [s, setS] = useState(null);
  useEffect(() => { api.get(`/roletas/${id}/escala`).then((x) => setS(x.data)).catch(() => setS(null)); }, [id, tick]);
  if (!s) return null;
  const v = s.verificacao || {};
  return (
    <Card className="space-y-1 p-4 text-sm" data-testid="roleta-escala-status">
      <p><span className="rounded-full bg-sky-100 px-2 py-0.5 text-xs font-bold text-sky-900" data-testid="roleta-escala-selo">Ligada à escala: {s.locais.join(", ") || "locais do produto"}</span>
        {s.participantes === "marcados" && <span className="ml-2 text-xs">· somente os marcados nesta roleta</span>}</p>
      <p data-testid="roleta-escala-periodo">{v.ok ? `${v.escala.nome} · período ${v.escala.inicio.split("-").reverse().join("/")} a ${v.escala.fim.split("-").reverse().join("/")}` : v.mensagem}</p>
      {v.aviso_fim && <p className="font-semibold text-amber-800">{v.aviso_fim}</p>}
      {v.aviso_inicio && <p className="font-semibold text-amber-800" data-testid="roleta-escala-status-aviso-inicio">{v.aviso_inicio}</p>}
      <p data-testid="roleta-escala-turno">Turno atual: <b>{s.turno ? `${s.turno.locais.join(", ")} – ${s.turno.inicio}–${s.turno.fim}` : s.vaga_vazia ? `vaga do plantão vazia (${s.vaga_vazia.inicio}–${s.vaga_vazia.fim}) – leads aguardam distribuição pelo SDR` : "fora do horário de plantão"}</b></p>
      <p data-testid="roleta-escala-de-plantao">De plantão agora: <b>{s.de_plantao.map((x) => x.nome).join(", ") || "ninguém"}</b></p>
      {s.fora.length > 0 && <p className="text-muted-foreground">Fora – não está de plantão: {s.fora.join(", ")}</p>}
      <p data-testid="roleta-escala-proxima">Próxima troca: {s.proxima_troca ? `${s.proxima_troca.hora} – entram ${s.proxima_troca.entram.join(", ")}` : "sem mais trocas hoje"}</p>
      {(can("roleta.quem_recebe") || user?.role === "ADMIN") && <QuemRecebe id={id} />}
    </Card>
  );
}

// Configurações: comportamento fora do plantão + prazo do aviso de término
export function EscalaRoletaCfg() {
  const { can, user } = useAuth();
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/roletas/escala/config").then((x) => setC(x.data)); }, []);
  if (!c) return null;
  const pode = can("roleta.escala_config") || user?.role === "ADMIN";
  const salvar = () => api.put("/roletas/escala/config", { aviso_dias: Number(c.aviso_dias), represado_aviso_min: Number(c.represado_aviso_min || 15) }).then(() => toast.success("Configuração salva")).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="space-y-3 p-4" data-testid="roleta-escala-cfg">
      <p className="font-semibold">Roleta ligada à escala</p>
      <div className="rounded-lg bg-secondary p-3 text-sm" data-testid="roleta-escala-cfg-regra">
        <p><b>No horário da escala:</b> recebem só os escalados do turno que marcaram "Estou no plantão" (no local, com GPS). Ninguém marcou → os leads ficam REPRESADOS e os gerentes decidem: liberar para a roleta ou continuar represando.</p>
        <p className="mt-1"><b>Fora do horário da escala:</b> o lead segue a ordem normal da roleta entre os participantes, com contador próprio.</p>
      </div>
      <label className="block text-xs font-semibold">Repetir o aviso de leads represados a cada (minutos)
        <input type="number" min={5} max={240} className="mt-1 block h-9 w-24 rounded border px-2 text-sm" value={c.represado_aviso_min ?? 15} disabled={!pode} onChange={(e) => setC({ ...c, represado_aviso_min: e.target.value })} data-testid="roleta-escala-cfg-represado-min" /></label>
      <label className="block text-xs font-semibold">Avisar quando a escala terminar em menos de (dias)
        <input type="number" min={1} max={60} className="mt-1 block h-9 w-24 rounded border px-2 text-sm" value={c.aviso_dias} disabled={!pode} onChange={(e) => setC({ ...c, aviso_dias: e.target.value })} data-testid="roleta-escala-cfg-dias" /></label>
      {pode && <Button onClick={salvar} data-testid="roleta-escala-cfg-salvar">Salvar</Button>}
    </Card>
  );
}
