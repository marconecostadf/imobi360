import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Send, MessageCircle, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { NativeSelect } from "@/components/Kit";
import { api, errMsg, BASE } from "@/lib/api";
import { useAuth } from "@/context/Auth";

const STATUS = ["Não enviado", "Enviado", "Enviado – senha vencida", "Primeiro acesso feito", "Cadastro completo", "Aprovado"];

function Resultado({ itens, onClose }) {
  return (
    <Dialog open={!!itens} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="acessos-resultado-dialog">
        <DialogHeader><DialogTitle>Envio de acessos</DialogTitle></DialogHeader>
        <div className="divide-y">
          {(itens || []).map((x) => (
            <div key={x.id} className="flex flex-wrap items-center justify-between gap-2 py-2" data-testid={`acessos-res-${x.id}`}>
              <div>
                <p className="font-medium">{x.nome}</p>
                <p className="text-xs text-muted-foreground">{x.erro ? `Não enviado: ${x.erro}` : `${x.email_ok ? "E-mail enviado" : "E-mail não enviado"} · ${x.com_senha ? "senha provisória gerada (48h)" : "só passo a passo"}`}</p>
              </div>
              {x.whatsapp_url && <a href={x.whatsapp_url} target="_blank" rel="noreferrer"><Button size="sm" variant="outline" data-testid={`acessos-whats-${x.id}`}><MessageCircle className="mr-1 h-4 w-4" />Enviar no WhatsApp</Button></a>}
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function AcessosEquipe() {
  const [us, setUs] = useState([]);
  const [filtro, setFiltro] = useState("");
  const [sel, setSel] = useState([]);
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get("/equipe/acessos").then(({ data }) => setUs(data)).catch(() => {});
  useEffect(() => { load(); }, []);
  const enviar = async (body, confirmTxt) => {
    if (confirmTxt && !window.confirm(confirmTxt)) return;
    setBusy(true);
    try { const { data } = await api.post("/equipe/enviar-acesso", body); setRes(data); setSel([]); load(); } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const lista = us.filter((u) => !filtro || u.status_acesso === filtro);
  const tog = (id) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  return (
    <Card className="mb-6 p-4" data-testid="acessos-equipe">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
        <div>
          <p className="font-semibold">Acessos dos corretores</p>
          <p className="text-xs text-muted-foreground">Envie login, senha provisória (48h) e o passo a passo por e-mail e WhatsApp.</p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <NativeSelect className="w-52" label="" value={filtro} onChange={setFiltro} placeholder="Todos os status" options={STATUS.map((s) => ({ value: s, label: s }))} testid="acessos-filtro" />
          <a href={`${BASE}/api/public/passo-a-passo.pdf`} target="_blank" rel="noreferrer"><Button size="sm" variant="outline" data-testid="acessos-pdf-btn"><FileText className="mr-1 h-4 w-4" />Passo a passo (PDF)</Button></a>
          <Button size="sm" variant="outline" disabled={busy || !sel.length} onClick={() => enviar({ user_ids: sel }, `Enviar acesso para ${sel.length} selecionado(s)? Quem ainda não acessou recebe nova senha provisória.`)} data-testid="acessos-enviar-sel-btn"><Send className="mr-1 h-4 w-4" />Enviar aos selecionados</Button>
          <Button size="sm" disabled={busy} onClick={() => enviar({ todos_pendentes: true }, "Enviar acesso a todos que ainda não fizeram o primeiro acesso?")} data-testid="acessos-enviar-todos-btn"><Send className="mr-1 h-4 w-4" />Enviar a todos os pendentes</Button>
        </div>
      </div>
      <div className="max-h-80 divide-y overflow-y-auto">
        {lista.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-2 py-2" data-testid={`acessos-row-${u.id}`}>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={sel.includes(u.id)} onChange={() => tog(u.id)} data-testid={`acessos-check-${u.id}`} />
              <span className="font-medium">{u.name}</span>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold" data-testid={`acessos-status-${u.id}`}>{u.status_acesso}</span>
            </label>
            <div className="flex items-center gap-2">
              {u.ultimo_envio && <span className="text-xs text-muted-foreground">último envio {new Date(u.ultimo_envio.data).toLocaleString("pt-BR")}</span>}
              <Button size="sm" variant="outline" disabled={busy} onClick={() => enviar({ user_ids: [u.id] }, `Enviar acesso para ${u.name}?${["Não enviado", "Enviado", "Enviado – senha vencida"].includes(u.status_acesso) ? " Uma nova senha provisória será gerada." : " Será enviado só o passo a passo."}`)} data-testid={`acessos-enviar-${u.id}`}>Enviar</Button>
            </div>
          </div>
        ))}
        {!lista.length && <p className="py-4 text-center text-sm text-muted-foreground">Nenhum usuário neste status.</p>}
      </div>
      <Resultado itens={res} onClose={() => setRes(null)} />
    </Card>
  );
}

function MsgCard({ titulo, url, campos, extra, testid }) {
  const { user } = useAuth();
  const prazos = ["GERENTE_ADM", "DIRETOR", "ADMIN"].includes(user?.role);
  const [d, setD] = useState(null);
  useEffect(() => { api.get(url).then(({ data }) => setD(data)).catch(() => {}); }, [url]);
  if (!d) return null;
  const salvar = async () => { try { await api.put(url, { mensagem: d.mensagem, ...(extra ? { validade_dias: Number(d.validade_dias), lembrete_horas: Number(d.lembrete_horas), validade_horas: Number(d.validade_horas), prazo_base_dias: Number(d.prazo_base_dias) } : {}) }); toast.success("Mensagem salva"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="mt-4 p-4" data-testid={testid}>
      <p className="font-semibold">{titulo}</p>
      <p className="mb-2 text-xs text-muted-foreground">Variáveis: {campos}</p>
      <textarea className="min-h-[120px] w-full rounded-md border p-2 text-sm" value={d.mensagem} onChange={(e) => setD({ ...d, mensagem: e.target.value })} data-testid={`${testid}-texto`} />
      {extra && <div className="mt-2 rounded-md border p-2" data-testid={`${testid}-prazos`}>
        <p className="text-xs font-semibold">Prazos do link de cadastro {prazos ? "" : "(somente Gerente Administrativo, Diretor e Administrador alteram)"}</p>
        <label className="mt-1 flex items-center gap-2 text-sm">Validade do link (horas)<input type="number" min={1} max={720} disabled={!prazos} className="w-20 rounded-md border p-1" value={d.validade_horas} onChange={(e) => setD({ ...d, validade_horas: e.target.value })} data-testid={`${testid}-validade-horas`} /></label>
        <label className="mt-1 flex items-center gap-2 text-sm">Base temporária: apagar cadastros recebidos sem tratamento após (dias)<input type="number" min={8} max={365} disabled={!prazos} className="w-20 rounded-md border p-1" value={d.prazo_base_dias} onChange={(e) => setD({ ...d, prazo_base_dias: e.target.value })} data-testid={`${testid}-prazo-base`} /></label>
        <p className="text-[11px] text-muted-foreground">Avisos: 6h antes de o link expirar; 2 dias sem tratamento (corretor); 5 dias (gerente); 7 dias antes de apagar.</p></div>}
      {extra && <label className="mt-2 flex items-center gap-2 text-sm">Lembrete ao corretor (e aviso ao gerente) se não validar em (horas)<input type="number" min={1} max={240} className="w-20 rounded-md border p-1" value={d.lembrete_horas} onChange={(e) => setD({ ...d, lembrete_horas: e.target.value })} data-testid={`${testid}-lembrete`} /></label>}
      <Button size="sm" className="mt-2" onClick={salvar} data-testid={`${testid}-salvar`}>Salvar</Button>
    </Card>
  );
}

export function MensagensRodada2() {
  return (
    <>
      <MsgCard titulo="Link de autocadastro do cliente" url="/config/autocadastro" campos="{PRIMEIRO_NOME} {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO} {NOME_CORRETOR} {LINK}" extra testid="cfg-autocadastro" />
      <MsgCard titulo="Envio de acesso ao corretor" url="/config/acesso-mensagem" campos="{PRIMEIRO_NOME} {LINK_DO_SISTEMA} {EMAIL} {SENHA_PROVISORIA} {LINK_DO_PASSO_A_PASSO} {NOME_GERENTE}" testid="cfg-acesso-msg" />
    </>
  );
}
