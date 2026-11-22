import { comMarca, nomeMarca } from "@/components/Marca";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Cake, MessageCircle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

const GESTORES = ["GERENTE", "DIRETOR", "ADMIN"];

export function AniversariantesCard() {
  const { user } = useAuth();
  const [d, setD] = useState(null);
  const ok = GESTORES.includes(user?.role);
  useEffect(() => { ok && api.get("/aniversarios").then((r) => setD(r.data)).catch(() => {}); }, [ok]);
  if (!ok || !d || (!d.hoje.length && !d.proximos.length)) return null;
  return (
    <Card className="mb-6" data-testid="aniversariantes-card">
      <h3 className="mb-2 flex items-center gap-2 font-display text-lg font-semibold"><Cake className="h-5 w-5 text-pink-600" />Aniversariantes</h3>
      {d.hoje.map((a) => (
        <div key={a.id} className="mb-2 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-pink-50 p-3" data-testid={`aniv-hoje-${a.id}`}>
          <span><b>Hoje: {a.nome}</b> <span className="text-xs text-muted-foreground">({a.cargo} – equipe {a.equipe})</span></span>
          {a.whatsapp_url && <Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => window.open(a.whatsapp_url, "_blank")} data-testid={`aniv-parabens-${a.id}`}><MessageCircle className="mr-1 h-4 w-4" />Enviar parabéns pelo WhatsApp</Button>}
        </div>
      ))}
      {d.proximos.length > 0 && <p className="mt-2 text-xs font-semibold uppercase text-muted-foreground">Próximos do mês</p>}
      {d.proximos.map((a) => <p key={a.id} className="text-sm" data-testid={`aniv-prox-${a.id}`}>{a.dia} · {a.nome} <span className="text-xs text-muted-foreground">({a.cargo} – equipe {a.equipe})</span></p>)}
    </Card>
  );
}

export default function AniversariosCfg() {
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/config/aniversarios").then((r) => setC(r.data)).catch((e) => toast.error(errMsg(e))); }, []);
  if (!c) return null;
  const save = async () => { try { const { sem_data, ...b } = c; await api.put("/config/aniversarios", b); toast.success("Aniversários da equipe salvos"); } catch (e) { toast.error(errMsg(e)); } };
  const canal = (k) => <label className="flex items-center gap-2 text-sm"><Switch checked={!!c.canais[k]} onCheckedChange={(v) => setC({ ...c, canais: { ...c.canais, [k]: v } })} data-testid={`aniv-canal-${k}`} />{{ push: "Push + sino", email: "E-mail", whatsapp: "Botão de WhatsApp" }[k]}</label>;
  return (
    <Card className="space-y-3" data-testid="aniversarios-cfg">
      <h3 className="font-display text-lg font-semibold">Aniversários da equipe</h3>
      <label className="flex items-center gap-2 text-sm font-semibold"><Switch checked={c.ativo} onCheckedChange={(v) => setC({ ...c, ativo: v })} data-testid="aniv-ativo" />Aviso diário aos Gerentes, Diretores e Administrador</label>
      <TextField label="Horário (Brasília)" type="time" value={c.horario} onChange={(v) => setC({ ...c, horario: v })} testid="aniv-horario" />
      <div className="flex flex-wrap gap-4">{canal("push")}{canal("email")}{canal("whatsapp")}</div>
      <div><p className="text-xs font-semibold uppercase text-muted-foreground">Modelo do aviso ([Nome], [cargo], [equipe])</p><Textarea value={c.modelo_aviso} onChange={(e) => setC({ ...c, modelo_aviso: e.target.value })} data-testid="aniv-modelo-aviso" /></div>
      <div><p className="text-xs font-semibold uppercase text-muted-foreground">Mensagem de parabéns</p><Textarea value={c.modelo_parabens} onChange={(e) => setC({ ...c, modelo_parabens: e.target.value })} data-testid="aniv-modelo-parabens" /></div>
      <label className="flex items-center gap-2 text-sm"><Switch checked={!!c.parabens_automatico} onCheckedChange={(v) => setC({ ...c, parabens_automatico: v })} data-testid="aniv-auto" />Parabéns automático ao aniversariante em nome da {comMarca("LUH", nomeMarca())}</label>
      <Button onClick={save} data-testid="aniv-salvar">Salvar</Button>
      <div data-testid="aniv-sem-data"><p className="text-xs font-semibold uppercase text-muted-foreground">Usuários sem data de nascimento ({c.sem_data.length})</p>
        <p className="text-sm">{c.sem_data.map((u) => `${u.nome} (${u.cargo})`).join(" · ") || "Todos com data cadastrada."}</p></div>
    </Card>
  );
}
