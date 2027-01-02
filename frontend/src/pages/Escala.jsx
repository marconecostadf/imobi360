import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "@/context/Auth";
import { PageHead } from "@/components/Kit";
import MinhaEscala from "@/components/escala/MinhaEscala";
import EscalaGeral from "@/components/escala/EscalaGeral";
import Montar from "@/components/escala/Montar";
import EditarManual from "@/components/escala/EditarManual";
import AvisosPlantao from "@/components/escala/AvisosPlantao";
import Locais from "@/components/escala/Locais";
import Solicitacoes from "@/components/escala/Solicitacoes";
import Trocas from "@/components/escala/Trocas";
import Painel from "@/components/escala/Painel";
import { Conflitos, Restricoes } from "@/components/escala/Regras";
import { Preferencias, Excecoes } from "@/components/escala/Turnos";
import { ErroEscalaDialog } from "@/components/escala/ErroEscala";
import { AbaBtn } from "@/components/escala/Aba";
import { AbaRoleta } from "@/components/PedidosRoleta";
import { api } from "@/lib/api";

export default function Escala() {
  const { user, can } = useAuth();
  const [sp, setSp] = useSearchParams();
  const ger = can("escala.gerenciar") || can("escala.montar");
  const autoriza = can("roleta.autorizar");
  const participa = ["CORRETOR", "SUPERVISOR"].includes(user?.role) && can("leads.ver");
  const [pedidos, setPedidos] = useState(0);
  useEffect(() => { if (autoriza) api.get("/roleta-pedidos").then((r) => setPedidos(r.data.pendentes.length)).catch(() => {}); }, [autoriza]);
  const v = can("escala.ver"); // sem escala.ver (ex.: SDR com "escala.geral"): só a Escala geral, para consulta
  const abas = [["minha", "Minha escala", v], ["geral", "Escala geral", true], ["trocas", "Trocas e cessões", v], ["solicitacoes", "Solicitações", v],
    ["montar", "Montar escala", ger], ["editar", "Editar escala manualmente", ger], ["avisos", "Avisos de plantão", can("escala.avisos")], ["locais", "Locais e parâmetros", ger], ["painel", "Painel", ger || can("escala.equipe")], ["conflitos", "Conflitos", ger], ["restricoes", "Indisponibilidades", v], ["preferencias", "Preferência de turno", v], ["roleta", autoriza ? "Pedidos da roleta" : "Participar da roleta", autoriza || participa], ["quantidades", "Exceções de quantidade", ger]].filter((a) => a[2]);
  const inicial = v ? "minha" : "geral";
  const [aba, setAba] = useState(sp.get("aba") || inicial);
  useEffect(() => { if (sp.get("aba")) setAba(sp.get("aba")); }, [sp]);
  const ir = (a) => { setAba(a); setSp({ aba: a }); };
  const C = { editar: EditarManual, avisos: AvisosPlantao, minha: MinhaEscala, geral: EscalaGeral, montar: Montar, locais: Locais, solicitacoes: Solicitacoes, trocas: Trocas, painel: Painel, conflitos: Conflitos, restricoes: Restricoes, preferencias: Preferencias, roleta: AbaRoleta, quantidades: Excecoes }[abas.some((a) => a[0] === aba) ? aba : inicial];
  return (
    <div>
      <ErroEscalaDialog />
      <PageHead title="Escala de plantões" sub="Plantões dos corretores nos empreendimentos" />
      <div className="mb-6 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-7" data-testid="escala-abas">
        {abas.map(([k, l]) => <AbaBtn key={k} chave={k} label={l} ativa={aba === k} onClick={() => ir(k)} aviso={k === "roleta" ? pedidos : 0} />)}
      </div>
      <C {...(C === AbaRoleta ? { onCount: setPedidos } : {})} />
    </div>
  );
}
