import { useEffect, useState } from "react";
import { toast } from "sonner";
import { BellRing, Trash2 } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Input } from "@/components/ui/input";
import { ativarPush, assinaturaAtual, estadoPush } from "@/lib/push";
import { useAuth } from "@/context/Auth";
import { ComoAtivar } from "@/components/NotifPrompt";

const EST = { granted: "Ativadas", denied: "Bloqueadas", default: "Não ativadas", unsupported: "Não suportadas neste navegador", ios_nao_instalado: "iPhone: instale o app na tela inicial" };

function Aparelho({ est, onChange }) {
  const [ap, setAp] = useState([]);
  const load = () => api.get("/me/dispositivos").then((r) => setAp(r.data.aparelhos)).catch(() => {});
  useEffect(() => { load(); }, []);
  const ativar = async () => { try { await ativarPush(); toast.success("Notificações ativadas neste aparelho"); load(); } catch (e) { toast.error(e.message); } onChange(); };
  const testar = async () => {
    try {
      const sub = est === "granted" ? await assinaturaAtual() : null;
      const { data } = await api.post("/push/test", { endpoint: sub?.endpoint || "" });
      data.entregues ? toast.success("Notificação de teste enviada para este aparelho") : toast.error(`Não entregue: ${data.erros.join("; ")}`);
    } catch (e) { toast.error(errMsg(e)); }
  };
  const remover = async (id) => { try { await api.delete(`/me/dispositivos/${id}`); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="space-y-3">
      <p className="text-sm">Neste aparelho: <b data-testid="notif-estado">{EST[est] || est}</b></p>
      <ComoAtivar estado={est} />
      <div className="flex flex-wrap gap-2">
        {est !== "granted" && est !== "denied" && est !== "ios_nao_instalado" && <Button size="sm" onClick={ativar} data-testid="notif-ativar-btn"><BellRing className="mr-1 h-4 w-4" />Ativar notificações</Button>}
        {(est === "granted" || ap.length > 0) && <Button size="sm" variant="outline" onClick={testar} data-testid="notif-testar-btn">{est === "granted" ? "Testar notificação neste aparelho" : "Testar nos meus aparelhos"}</Button>}
      </div>
      <div>
        <p className="mb-1 text-xs font-semibold uppercase text-muted-foreground">Aparelhos inscritos</p>
        {ap.map((a) => (
          <div key={a.id} className="flex items-center justify-between border-b py-1.5 text-sm" data-testid={`notif-aparelho-${a.id}`}>
            <span>{a.nome} <span className="text-xs text-muted-foreground">· desde {fmtDateTime(a.created_at)}{a.status ? ` · ${a.status}` : ""}</span></span>
            <Button size="sm" variant="ghost" onClick={() => remover(a.id)} data-testid={`notif-aparelho-remover-${a.id}`}><Trash2 className="h-4 w-4" /></Button>
          </div>
        ))}
        {!ap.length && <p className="text-sm text-muted-foreground" data-testid="notif-sem-aparelhos">Nenhum aparelho inscrito.</p>}
      </div>
    </div>
  );
}

function Preferencias() {
  const [p, setP] = useState(null);
  useEffect(() => { api.get("/me/notif-prefs").then((r) => setP(r.data)).catch(() => {}); }, []);
  const { user } = useAuth();
  const [h, setH] = useState(null);
  useEffect(() => { if (p && !h) setH(p.horario); }, [p]); // eslint-disable-line
  const salvarH = async () => { try { await api.put("/me/notif-horario", h); toast.success("Horário salvo"); } catch (e) { toast.error(errMsg(e)); } };
  if (!p || !h) return null;
  const tog = (t, on) => setP({ ...p, push_off: on ? p.push_off.filter((x) => x !== t) : [...p.push_off, t] });
  const s = p.silencio;
  const salvar = async () => { try { await api.put("/me/notif-prefs", { push_off: p.push_off, silencio: s }); toast.success("Preferências salvas"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">Ligue ou desligue o PUSH por tipo. O sino da dashboard sempre recebe tudo. Avisos críticos (lead atribuído, aprovação pendente, visita em 2 horas, versão obrigatória) sempre chegam.</p>
      <div className="grid gap-2 sm:grid-cols-2">
        {Object.entries(p.tipos).map(([t, l]) => (
          <label key={t} className="flex items-center justify-between rounded-lg border px-3 py-2 text-sm">{l}<Switch checked={!p.push_off.includes(t)} onCheckedChange={(v) => tog(t, v)} data-testid={`notif-pref-${t}`} /></label>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3 rounded-lg border px-3 py-2 text-sm">
        <label className="flex items-center gap-2"><Switch checked={s.ativo} onCheckedChange={(v) => setP({ ...p, silencio: { ...s, ativo: v } })} data-testid="notif-silencio-ativo" />Horário de silêncio</label>
        das <Input type="time" className="w-28" value={s.inicio} onChange={(e) => setP({ ...p, silencio: { ...s, inicio: e.target.value } })} data-testid="notif-silencio-inicio" />
        às <Input type="time" className="w-28" value={s.fim} onChange={(e) => setP({ ...p, silencio: { ...s, fim: e.target.value } })} data-testid="notif-silencio-fim" />
        <span className="text-xs text-muted-foreground">(push não crítico fica só na dashboard)</span>
      </div>
      <Button size="sm" onClick={salvar} data-testid="notif-prefs-salvar">Salvar preferências</Button>
      {user?.role === "CORRETOR" && <div className="flex flex-wrap items-center gap-3 rounded-lg border px-3 py-2 text-sm" data-testid="notif-horario">
        <b>Horário de recebimento de notificações</b>
        das <Input type="time" className="w-28" value={h.inicio} onChange={(e) => setH({ ...h, inicio: e.target.value })} data-testid="notif-horario-inicio" />
        às <Input type="time" className="w-28" value={h.fim} onChange={(e) => setH({ ...h, fim: e.target.value })} data-testid="notif-horario-fim" />
        <Button size="sm" variant="outline" onClick={salvarH} data-testid="notif-horario-salvar">Salvar horário</Button>
        <span className="w-full text-xs text-muted-foreground">Fora do horário (Brasília) o push não chega: fica no sino e, no início da faixa, você recebe um resumo. No plantão você recebe sempre.</span>
      </div>}
    </div>
  );
}

export function NotifPerfil() {
  const [est, setEst] = useState(estadoPush());
  return (
    <Card id="notificacoes" data-testid="perfil-notificacoes">
      <h3 className="mb-4 font-display text-lg font-semibold">Notificações</h3>
      <Aparelho est={est} onChange={() => setEst(estadoPush())} />
      <div className="mt-6"><Preferencias /></div>
    </Card>
  );
}
