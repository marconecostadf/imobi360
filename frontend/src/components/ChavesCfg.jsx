import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Card, TextField } from "@/components/Kit";
import { useAuth } from "@/context/Auth";
import { MatCfg } from "@/components/Materiais";

const MOD = [["confirmacao", "Confirmação de retirada (com o link)"], ["senhas", "Envio das senhas de acesso"], ["lembrete", "Lembrete antes do vencimento"], ["cobranca", "Cobrança de devolução"], ["devolucao", "Devolução registrada"]];
const CARGOS = [["SDR", "SDR"], ["CONTROLADOR_CHAVES", "Controlador de chaves"], ["SUPERVISOR", "Supervisor"], ["GERENTE", "Gerente"], ["GERENTE_ADM", "Gerente Administrativo"]];

export function ChavesCfg() {
  const { can } = useAuth();
  const [c, setC] = useState(null);
  const load = () => api.get("/chaves/config").then((r) => setC(r.data));
  useEffect(() => { load(); }, []);
  if (!c) return null;
  const N = (k, l) => <TextField label={l} type="number" value={c[k]} onChange={(v) => setC({ ...c, [k]: v })} testid={`chaves-cfg-${k}`} />;
  const salvar = () => api.put("/chaves/config", c).then(() => toast.success("Controle de chaves salvo")).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="space-y-4 p-4" data-testid="chaves-cfg"><p className="font-semibold">Controle de chaves e materiais</p>
      <p className="text-sm font-semibold">Chaves (prazos, lembretes, cobranças e escalonamento valem só para chaves)</p>
      <div className="grid gap-3 md:grid-cols-4">{N("prazo_padrao_h", "Prazo padrão (horas)")}{N("prazo_max_h", "Prazo máximo (horas)")}{N("confirmacao_min", "Reenviar link sem confirmação (min)")}{N("selfie_meses", "Guardar selfies (meses após devolução)")}
        {N("lembrete_antes_h", "Lembrete antes do vencimento (horas)")}{N("cobranca_intervalo_h", "Cobrança a cada (horas)")}{N("cobrancas_max_dia", "Limite de cobranças por dia")}{N("escalonar_apos", "Avisar o Gerente após X cobranças")}
        <TextField label="Envio permitido de" value={c.horario_ini} onChange={(v) => setC({ ...c, horario_ini: v })} testid="chaves-cfg-horario-ini" />
        <TextField label="até" value={c.horario_fim} onChange={(v) => setC({ ...c, horario_fim: v })} testid="chaves-cfg-horario-fim" /></div>
      <div><p className="text-xs font-semibold">Cargos responsáveis pelo controle e pelos alertas</p>
        <div className="flex flex-wrap gap-3">{CARGOS.filter(([v]) => v !== "CONTROLADOR_CHAVES" || c.controlador_criado).map(([v, l]) => <label key={v} className="flex items-center gap-1 text-sm">
          <Checkbox checked={c.cargos.includes(v)} onCheckedChange={(x) => setC({ ...c, cargos: x ? [...c.cargos, v] : c.cargos.filter((y) => y !== v) })} data-testid={`chaves-cfg-cargo-${v}`} />{l}</label>)}</div>
        {!c.controlador_criado && can("chaves.config") && <Button size="sm" variant="outline" className="mt-2" onClick={() => api.post("/chaves/criar-cargo").then(() => { toast.success('Cargo "Controlador de chaves" criado na estrutura de cargos'); load(); }).catch((e) => toast.error(errMsg(e)))} data-testid="chaves-cfg-criar-cargo">Criar cargo "Controlador de chaves"</Button>}</div>
      <div className="space-y-2"><p className="text-xs font-semibold">Modelos das mensagens · campos: [nome de quem retirou] [imóvel/endereço] [itens] [prazo] [link de confirmação] [nome da imobiliária] {"(senhas: [senhas])"}</p>
        {MOD.map(([k, l]) => <div key={k}><label className="text-xs">{l}</label><textarea rows={3} className="w-full rounded border p-2 text-sm" value={c.modelos[k]} onChange={(e) => setC({ ...c, modelos: { ...c.modelos, [k]: e.target.value } })} data-testid={`chaves-cfg-modelo-${k}`} /></div>)}</div>
      <p className="text-xs text-muted-foreground">Envio das mensagens: sem integração automática de WhatsApp configurada, cada mensagem fica pronta com o botão "Enviar pelo WhatsApp" para o responsável disparar.</p>
      {can("chaves.config") && <Button onClick={salvar} data-testid="chaves-cfg-salvar">Salvar chaves</Button>}
      <MatCfg controladorCriado={c.controlador_criado} podeSalvar={can("chaves.config")} />
    </Card>
  );
}

export function ChavesImovel({ imovelId }) {
  const [d, setD] = useState(null);
  useEffect(() => { api.get(`/chaves/imovel/${imovelId}`).then((r) => setD(r.data)).catch(() => {}); }, [imovelId]);
  if (!d) return null;
  return (
    <Card className="space-y-1 p-3" data-testid="imovel-chaves"><p className="text-sm font-semibold">Chaves</p>
      {!d.kit ? <p className="text-xs text-muted-foreground">Sem kit cadastrado.</p> : <>
        <p className="text-xs" data-testid="imovel-chaves-situacao">Kit {d.kit.codigo} · {{ disponivel: "Disponível", retirado: "Retirado", aguardando: "Aguardando confirmação" }[d.kit.situacao]} · {d.kit.local_guarda}</p>
        {d.historico.slice(0, 10).map((r) => <p key={r.id} className="text-xs text-muted-foreground">{new Date(r.retirada_em).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })} · {r.retirante_nome} · {r.situacao_rotulo}</p>)}</>}
    </Card>
  );
}
