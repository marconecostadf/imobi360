import { AvisosImportantes } from "@/components/AvisosImportantes";
import BoasVindas from "@/components/BoasVindas";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from "recharts";
import { Cake, Clock, AlertTriangle, CalendarClock } from "lucide-react";
import { api, brl, tempoRestante } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Stat, Empty } from "@/components/Kit";
import { AniversariantesCard } from "@/components/AniversariosCfg";
import { Button } from "@/components/ui/button";
import { AgendaHoje } from "@/pages/Agenda";
import { ProgramacaoDia } from "@/pages/Cadencia";
import { MinhaRoletaPlantao } from "@/components/RoletaPlantao";
import { MinhaPosicao } from "@/components/RoletaOrdem";
import { AvisoAguardando } from "@/components/LeadsAguardando";
import { PlantaoNotifBanner } from "@/components/PlantaoNotifBanner";
import { MeuPlantaoHoje, PresencaHoje } from "@/components/PresencaPlantao";
import { RepresadosCard } from "@/components/RepresadosCard";
import { PedidosRoleta } from "@/components/PedidosRoleta";
import { TriagemCard } from "@/components/TriagemCard";
import { InstaladorSimulador } from "@/components/InstaladorSimulador";
import { useEspelhoAtivo } from "@/lib/espelho";

const ResRow = ({ r }) => {
  return (
    <div className="flex items-center justify-between border-b py-2.5 last:border-0 text-sm">
      <div>
        <p className="font-medium">{r.loteamento_nome} · {r.organizacao} {r.quadra} / Lote {r.lote}</p>
        <p className="text-xs text-muted-foreground">{r.cliente_nome || "sem cliente"} · {r.corretor_name}</p>
      </div>
      <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${r.status === "pendente" || !r.expires_at ? "bg-slate-100 text-slate-700" : (new Date(r.expires_at) - new Date()) <= 6e5 * (r.cliente_id ? 3 : 1) ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-800"}`}>
        {r.status === "pendente" ? "aguardando gerente" : r.tipo === "contrato" ? "contrato emitido" : !r.expires_at ? "sem vencimento" : `vence em ${tempoRestante(r.expires_at)}`}
      </span>
    </div>
  );
};

export default function Dashboard() {
  const { user, can } = useAuth();
  const [d, setD] = useState(null);
  const espelhoAtivo = useEspelhoAtivo(can("espelho.ver"));
  useEffect(() => {
    api.get("/dashboard").then((r) => setD(r.data)).catch(() => setD(false));
  }, []);
  if (d === false) return <div data-testid="dashboard-page"><BoasVindas /><AvisosImportantes /></div>;
  if (!d) return <p className="text-muted-foreground">Carregando painel…</p>;
  const tot = d.lotes.reduce((a, l) => ({ disp: a.disp + l.disponivel, res: a.res + l.reservado, vend: a.vend + l.vendido }), { disp: 0, res: 0, vend: 0 });
  const gestor = can("painel.gestor");
  return (
    <div data-testid="dashboard-page">
      {user?.role === "CORRETOR" && <PlantaoNotifBanner />}
      <BoasVindas />
      <AvisosImportantes />
      <AniversariantesCard />
      <PageHead title={gestor ? "Painel" : "Meu painel"} sub={gestor ? "Visão geral da equipe e dos loteamentos." : "Seus clientes, reservas e simulações."}>
        {can("orcamento.criar") && <Button asChild className="rounded-full" data-testid="dash-new-orcamento"><Link to="/orcamento/novo">Nova simulação</Link></Button>}
        {can("espelho.ver") && espelhoAtivo && <Button asChild variant="outline" className="rounded-full"><Link to="/espelho">Abrir espelho</Link></Button>}
      </PageHead>
      {can("orcamento.criar") && <InstaladorSimulador />}
      {can("leads.ver") && !can("leads.distribuir") && <><MinhaRoletaPlantao /><MinhaPosicao /></>}
      {can("escala.ver") && <MeuPlantaoHoje />}
      {can("leads.distribuir") && <AvisoAguardando />}
      {(can("escala.equipe") || can("leads.distribuir") || can("roleta.gerenciar")) && <RepresadosCard />}
      {can("roleta.autorizar") && <PedidosRoleta resumo />}
      {can("triagem.atuar") && <TriagemCard />}
      {(can("escala.equipe") || can("leads.distribuir")) && <PresencaHoje />}
      {can("leads.ver") && <div className="mb-6"><ProgramacaoDia compacto /></div>}
      {can("agenda.ver") && <div className="mb-6"><AgendaHoje /></div>}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Disponíveis" value={tot.disp} tone="st-disponivel" testid="stat-disponiveis" />
        <Stat label="Reservados" value={tot.res} tone="st-reservado" testid="stat-reservados" />
        <Stat label="Vendidos" value={tot.vend} tone="st-vendido" testid="stat-vendidos" />
        <Stat label="Reservas ativas" value={d.reservas_ativas} testid="stat-reservas-ativas" />
        <Stat label={gestor ? "Clientes (equipe)" : "Meus clientes"} value={d.clientes} testid="stat-clientes" />
        <Stat label="Propostas pendentes" value={d.propostas_pendentes} testid="stat-propostas" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <h3 className="mb-4 font-display text-lg font-semibold">Lotes por status por produto</h3>
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={d.lotes} margin={{ left: -20 }}>
                <XAxis dataKey="nome" tick={{ fontSize: 11 }} interval={0} angle={-12} height={50} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="disponivel" name="Disponível" stackId="a" fill="#10B981" />
                <Bar dataKey="reservado" name="Reservado" stackId="a" fill="#F59E0B" />
                <Bar dataKey="vendido" name="Vendido" stackId="a" fill="#EF4444" />
                <Bar dataKey="indisponivel" name="Indisponível" stackId="a" fill="#94A3B8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card data-testid="dash-vencendo">
          <h3 className="mb-3 flex items-center gap-2 font-display text-lg font-semibold"><Clock className="h-4 w-4 text-amber-600" /> Reservas vencendo (24h)</h3>
          {d.reservas_vencendo.length ? d.reservas_vencendo.map((r) => <ResRow key={r.id} r={r} />) : <Empty>Nenhuma reserva vencendo.</Empty>}
          {gestor && (d.reservas_pendentes > 0 || d.descontos_pendentes > 0) && (
            <div className="mt-4 flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="dash-aprovacoes">
              <AlertTriangle className="mt-0.5 h-4 w-4" />
              <span>{d.reservas_pendentes} reserva(s) extra e {d.descontos_pendentes} pedido(s) de simulação aguardando aprovação. <Link className="font-semibold underline" to="/reservas">Ver</Link></span>
            </div>
          )}
        </Card>
      </div>
      <div className="mt-6 grid gap-6 md:grid-cols-2 xl:grid-cols-3">
        <Card>
          <h3 className="mb-3 flex items-center gap-2 font-display text-lg font-semibold"><CalendarClock className="h-4 w-4" /> Minhas reservas</h3>
          {d.minhas_reservas.length ? d.minhas_reservas.map((r) => <ResRow key={r.id} r={r} />) : <Empty>Sem reservas.</Empty>}
        </Card>
        <Card>
          <h3 className="mb-3 font-display text-lg font-semibold">Vendas do mês</h3>
          <p className="mb-3 text-sm">Comissões previstas (propostas em andamento): <b className="tabular" data-testid="dash-comissoes">{brl(d.comissoes_previstas)}</b></p>
          {d.vendas_mes.length ? d.vendas_mes.map((v) => (
            <div key={v.corretor} className="flex justify-between border-b py-2 text-sm last:border-0"><span>{v.corretor} ({v.qtd})</span><span className="tabular font-semibold">{brl(v.vgv)}</span></div>
          )) : <Empty>Nenhuma venda registrada neste mês.</Empty>}
          <h4 className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Funil de clientes</h4>
          <div className="flex flex-wrap gap-2">{Object.entries(d.funil).map(([k, v]) => <span key={k} className="rounded-full bg-secondary px-3 py-1 text-xs font-medium">{k}: {v}</span>)}</div>
        </Card>
        {gestor && (
          <Card data-testid="dash-aniversariantes">
            <h3 className="mb-3 flex items-center gap-2 font-display text-lg font-semibold"><Cake className="h-4 w-4 text-amber-600" /> Aniversariantes do mês</h3>
            {d.aniversariantes.length ? d.aniversariantes.map((a) => (
              <div key={a.nome} className="flex justify-between border-b py-2 text-sm last:border-0"><span>{a.nome}</span><span className="tabular text-muted-foreground">dia {a.dia}</span></div>
            )) : <Empty>Ninguém faz aniversário este mês.</Empty>}
          </Card>
        )}
      </div>
    </div>
  );
}
