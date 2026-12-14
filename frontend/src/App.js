import { useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider, useAuth } from "@/context/Auth";
import Layout from "@/components/Layout";
import Login from "@/pages/Login";
import Simulador from "@/pages/Simulador";
import FirstAccess from "@/pages/FirstAccess";
import ForceChange from "@/pages/ForceChange";
import Dashboard from "@/pages/Dashboard";
import Espelho from "@/pages/Espelho";
import Orcamento from "@/pages/Orcamento";
import Orcamentos from "@/pages/Orcamentos";
import Reservas from "@/pages/Reservas";
import Pessoas from "@/pages/Pessoas";
import PessoaForm from "@/pages/PessoaForm";
import Loteamentos from "@/pages/Loteamentos";
import LoteamentoDetail from "@/pages/LoteamentoDetail";
import Tabelas from "@/pages/Tabelas";
import Usuarios from "@/pages/Usuarios";
import Mensagens from "@/pages/Mensagens";
import Extracao from "@/pages/Extracao";
import ExtracaoHistorico from "@/pages/ExtracaoHistorico";
import BoletosAGerar from "@/pages/BoletosAGerar";
import ContasPagar from "@/pages/ContasPagar";
import MinhasVendas from "@/pages/MinhasVendas";
import MeuExtrato from "@/pages/MeuExtrato";
import Integracoes from "@/pages/Integracoes";
import CaptacaoIntegracoes from "@/pages/CaptacaoIntegracoes";
import Triagem from "@/pages/Triagem";
import MeuPerfil from "@/pages/MeuPerfil";
import Configuracoes from "@/pages/Configuracoes";
import Atividades from "@/pages/Atividades";
import PublicLoteamento from "@/pages/PublicLoteamento";
import { SiteInicio, SiteItem, eSite } from "@/pages/Site";
import Propostas from "@/pages/Propostas";
import Assinar from "@/pages/Assinar";
import TermoVisita from "@/pages/TermoVisita";
import Imoveis from "@/pages/Imoveis";
import { ImovelResumo } from "@/components/ImovelTerceiros";
import PublicImovel from "@/pages/PublicImovel";
import EsqueciSenha from "@/pages/EsqueciSenha";
import CriarConta from "@/pages/CriarConta";
import CadastroImobiliaria from "@/pages/CadastroImobiliaria";
import Imobiliarias from "@/pages/Imobiliarias";
import Imobi360 from "@/pages/Imobi360";
import Equipe from "@/pages/Equipe";
import Leads from "@/pages/Leads";
import Agenda from "@/pages/Agenda";
import PublicOrc from "@/pages/PublicOrc";
import Notificacoes from "@/pages/Notificacoes";
import ResumoDiario from "@/pages/ResumoDiario";
import PublicAutocadastro from "@/pages/PublicAutocadastro";
import PublicContato from "@/pages/PublicContato";
import LinksContato from "@/pages/LinksContato";
import PassoAPasso from "@/pages/PassoAPasso";
import Autocadastros from "@/pages/Autocadastros";
import Roleta from "@/pages/Roleta";
import Celulares from "@/pages/Celulares";
import Escala from "@/pages/Escala";
import Solicitacoes from "@/pages/Solicitacoes";
import LeadsDescarte from "@/pages/LeadsDescarte";
import MeuCRM from "@/pages/MeuCRM";
import Cadencia from "@/pages/Cadencia";
import Chaves from "@/pages/Chaves";
import PublicChave from "@/pages/PublicChave";
import PublicMaterial from "@/pages/PublicMaterial";
import Avaliacoes from "@/pages/Avaliacoes";
import { AceiteTermos, CompletarCadastro, EmAnalise } from "@/pages/CompletarCadastro";
import Sobre from "@/pages/Sobre";
import VersoesApp from "@/pages/VersoesApp";
import Regressao from "@/pages/Regressao";
import FichaAvaliacao from "@/pages/FichaAvaliacao";
import DadosTeste from "@/pages/DadosTeste";
import PainelDiretor from "@/pages/PainelDiretor";
import { FlyersPage, MensagensPadraoPage } from "@/components/FlyersMsgs";
import { BackupPage, LgpdAcessosPage } from "@/components/Lgpd";
import AprovacoesUsuarios from "@/pages/AprovacoesUsuarios";
import Termos from "@/pages/Termos";
import { AgendaVencidaHost } from "@/components/AgendaVencida";

function Private({ children, perm }) {
  const { user, can } = useAuth();
  if (user === null) return <div className="grid h-screen place-items-center text-muted-foreground" data-testid="app-loading">Carregando…</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.cadastro_status === "senha" || user.must_change_password) return <ForceChange />;
  if (user.cadastro_status === "completar") return <CompletarCadastro />;
  if (user.cadastro_status === "analise") return <EmAnalise />;
  if (user.cadastro_status === "termos") return <AceiteTermos />;
  if (perm && !(Array.isArray(perm) ? perm.some(can) : can(perm))) return <Layout><div className="rounded-xl border border-dashed p-10 text-center text-muted-foreground" data-testid="sem-permissao">Sem permissão para acessar esta tela.</div></Layout>;
  return <Layout>{children}</Layout>;
}

const P = (el, perm) => <Private perm={perm}>{el}</Private>;
// Cada entrada em "Nova simulação" (menu, espelho, lead...) abre a tela do zero, mesmo vindo de outra simulação aberta
function OrcamentoNovo() {
  const { key } = useLocation();
  return <Orcamento key={key} />;
}

function ExtracaoClientesRoute() {
  const { user } = useAuth();
  return ["SDR", "CORRETOR"].includes(user?.role) ? <Navigate to="/extracao/leads" replace /> : P(<Extracao base="clientes" key="c" />, "extracao.usar");
}

// No domínio da imobiliária (Configurações → Site) o endereço abre o site de imóveis, não o sistema.
function SiteRaiz() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/imovel/:ref/*" element={<SiteItem raiz tipo="imovel" />} />
        <Route path="/empreendimento/:ref/*" element={<SiteItem raiz tipo="produto" />} />
        <Route path="*" element={<SiteInicio raiz />} />
      </Routes>
    </BrowserRouter>
  );
}

export default function App() {
  const [site, setSite] = useState(null);
  useEffect(() => { eSite().then(setSite); }, []);
  if (site === null) return null;
  if (site) return <SiteRaiz />;
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/simulador" element={<Simulador />} />
          <Route path="/primeiro-acesso" element={<FirstAccess />} />
          <Route path="/termos" element={<Termos tipo="termos" />} />
          <Route path="/privacidade" element={<Termos tipo="privacidade" />} />
          <Route path="/sobre" element={P(<Sobre />)} />
          <Route path="/versoes-app" element={P(<VersoesApp />, "versoes.gerenciar")} />
          <Route path="/regressao" element={P(<Regressao />, "regressao.rodar")} />
          <Route path="/painel-diretor" element={P(<PainelDiretor />)} />
          <Route path="/flyers" element={P(<FlyersPage />)} />
          <Route path="/mensagens-padrao" element={P(<MensagensPadraoPage />)} />
          <Route path="/backup" element={P(<BackupPage />)} />
          <Route path="/lgpd" element={P(<LgpdAcessosPage />)} />
          <Route path="/dados-teste" element={P(<DadosTeste />, "dados_teste.gerenciar")} />
          <Route path="/imobiliarias" element={P(<Imobiliarias />)} />
          <Route path="/aprovacoes-usuarios" element={P(<AprovacoesUsuarios />, "usuarios.aprovar")} />
          <Route path="/esqueci-senha" element={<EsqueciSenha />} />
          <Route path="/criar-conta" element={<CriarConta />} />
          <Route path="/cadastro-imobiliaria" element={<CadastroImobiliaria />} />
          <Route path="/imobi360" element={<Imobi360 />} />
          <Route path="/site" element={<SiteInicio />} />
          <Route path="/site/imovel/:ref/*" element={<SiteItem tipo="imovel" />} />
          <Route path="/site/empreendimento/:ref/*" element={<SiteItem tipo="produto" />} />
          <Route path="/p/l/:id" element={<PublicLoteamento />} />
          <Route path="/p/i/:id" element={<PublicImovel />} />
          <Route path="/assinar/:token" element={<Assinar />} />
          <Route path="/visita/:token" element={<TermoVisita />} />
          <Route path="/o/:token" element={<PublicOrc />} />
          <Route path="/chave/:tok" element={<PublicChave />} />
          <Route path="/material/:tok" element={<PublicMaterial />} />
          <Route path="/cadastro/:token" element={<PublicAutocadastro />} />
          <Route path="/contato/:slug" element={<PublicContato />} />
          <Route path="/passo-a-passo" element={<PassoAPasso />} />
          <Route path="/autocadastros" element={P(<Autocadastros />, "pessoas.editar")} />
          <Route path="/autocadastro/:id" element={P(<Autocadastros />, "pessoas.editar")} />
          <Route path="/propostas" element={P(<Propostas />, "propostas.emitir")} />
          <Route path="/propostas/:id" element={P(<Propostas />, "propostas.emitir")} />
          <Route path="/imoveis" element={P(<Imoveis />, "imoveis.ver")} />
          <Route path="/imoveis/resumo/:id" element={P(<ImovelResumo />, "imoveis.ver")} />
          <Route path="/imoveis/:id" element={P(<Imoveis />, "imoveis.ver")} />
          <Route path="/" element={P(<Dashboard />)} />
          <Route path="/espelho" element={P(<Espelho />, "espelho.ver")} />
          <Route path="/orcamento/novo" element={P(<OrcamentoNovo />, "orcamento.criar")} />
          <Route path="/orcamentos" element={P(<Orcamentos />, "orcamento.criar")} />
          <Route path="/orcamentos/:id" element={P(<Orcamentos />, "orcamento.criar")} />
          <Route path="/reservas" element={P(<Reservas />, "reserva.criar")} />
          <Route path="/clientes" element={<Navigate to="/pessoas?papel=cliente" replace />} />
          <Route path="/proprietarios" element={<Navigate to="/pessoas?papel=proprietario" replace />} />
          <Route path="/pessoas" element={P(<Pessoas />, "pessoas.ver")} />
          <Route path="/pessoas/:id" element={P(<PessoaForm />, "pessoas.ver")} />
          <Route path="/clientes/:id" element={P(<PessoaForm tipo="cliente" />, "pessoas.ver")} />
          <Route path="/proprietarios/:id" element={P(<PessoaForm tipo="proprietario" />, "pessoas.ver")} />
          <Route path="/meu-crm" element={P(<MeuCRM />)} />
          <Route path="/cadencia" element={P(<Cadencia />)} />
          <Route path="/avaliacoes" element={P(<Avaliacoes />)} />
          <Route path="/avaliacoes/:id/ficha" element={P(<FichaAvaliacao />)} />
          <Route path="/chaves" element={P(<Chaves />)} />
          <Route path="/leads-descarte" element={P(<LeadsDescarte />, "leads.gerenciar")} />
          <Route path="/loteamentos" element={P(<Loteamentos />, "loteamentos.ver")} />
          <Route path="/loteamentos/:id" element={P(<LoteamentoDetail />, "loteamentos.ver")} />
          <Route path="/tabelas" element={P(<Tabelas />, "tabelas.gerenciar")} />
          <Route path="/usuarios" element={P(<Usuarios />, "usuarios.gerenciar")} />
          <Route path="/equipe" element={P(<Equipe />)} />
          <Route path="/leads" element={P(<Leads />)} />
          <Route path="/agenda" element={P(<Agenda />, "agenda.ver")} />
          <Route path="/roleta" element={P(<Roleta />, ["roleta.gerenciar", "roleta.plantao", "roleta.ordem"])} />
          <Route path="/celulares" element={P(<Celulares />, ["integracoes.gerenciar", "equipe.editar"])} />
          <Route path="/solicitacoes" element={P(<Solicitacoes />)} />
          <Route path="/perfil" element={P(<MeuPerfil />)} />
          <Route path="/notificacoes" element={P(<Notificacoes />)} />
          <Route path="/resumo-diario" element={P(<ResumoDiario />)} />
          <Route path="/resumo-diario/:id" element={P(<ResumoDiario />)} />
          <Route path="/mensagens-equipe" element={P(<Mensagens publico="equipe" key="equipe" />, "mensagens.equipe")} />
          <Route path="/mensagens-clientes" element={P(<Mensagens publico="clientes" key="clientes" />, "mensagens.clientes")} />
          <Route path="/extracao/clientes" element={<ExtracaoClientesRoute />} />
          <Route path="/extracao/leads" element={P(<Extracao base="leads" key="l" />, "extracao.usar")} />
          <Route path="/extracao" element={P(<ExtracaoHistorico />, "extracao.usar")} />
          <Route path="/boletos" element={P(<BoletosAGerar />, ["boletos.solicitar", "boletos.aprovar"])} />
          <Route path="/contas-a-pagar" element={P(<ContasPagar />, "comissoes.gerenciar")} />
          <Route path="/minhas-vendas" element={P(<MinhasVendas />, "vendas.minhas")} />
          <Route path="/meu-extrato" element={P(<MeuExtrato />)} />
          <Route path="/integracoes" element={P(<Integracoes />, "integracoes.gerenciar")} />
          <Route path="/integracoes-captacao" element={P(<CaptacaoIntegracoes />, "captacao.integracoes")} />
          <Route path="/triagem" element={P(<Triagem />, "triagem.atuar")} />
          <Route path="/links-contato" element={P(<LinksContato />, "captacao.links")} />
          <Route path="/configuracoes" element={P(<Configuracoes />, ["config.gerenciar", "config.equipe"])} />
          <Route path="/escala" element={P(<Escala />, ["escala.ver", "escala.geral"])} />
          <Route path="/atividades" element={P(<Atividades />, "notificacoes.ver")} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      <AgendaVencidaHost />
      <Toaster richColors position="bottom-right" />
    </AuthProvider>
  );
}
