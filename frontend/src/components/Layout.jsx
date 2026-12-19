import { useEffect, useState } from "react";
import { NavLink, useNavigate, useLocation } from "react-router-dom";
import { ClipboardCheck, ChevronsLeft, ChevronsRight, LayoutDashboard, Grid3x3, Calculator, CalendarClock, Users, Building2, MapPinned, FileSpreadsheet, UserCog, Settings, Activity, Bell, LogOut, Menu, X, UserRound, Download, FileSignature, Home, KeyRound, Inbox, CalendarDays, Shuffle, Send, CalendarCheck, Info, Smartphone, ArrowLeft } from "lucide-react";
import { Logo, MarcaTxt } from "@/components/Marca";
import AvisoVersao from "@/components/AvisoVersao";
import { NovidadesJanela } from "@/components/Novidades";
import NotifPrompt from "@/components/NotifPrompt";
import OfertaInstalacao from "@/components/OfertaInstalacao";
import { InstalarAppBtn } from "@/components/InstalarApp";
import { PendenciasOffline } from "@/components/PendenciasOffline";
import { EscolhaWhats } from "@/components/EscolhaWhats";
import { PermissaoExplica } from "@/components/PermissaoExplica";
import { NotifItem, useAbrirNotif } from "@/components/NotifItem";
import { APP_VERSION } from "@/version";
import { NovaVersao } from "@/components/NovaVersao";
import PushToggle from "@/components/PushToggle";
import { useAuth } from "@/context/Auth";
import { api, fmtDateTime, fileUrl } from "@/lib/api";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Button } from "@/components/ui/button";
import { AtualizarVersaoBtn } from "@/components/AtualizarVersao";
import { OfertaBiometria } from "@/components/Biometria";
import { BuscaSistema } from "@/components/BuscaSistema";
import { norm } from "@/lib/buscaSistema";
import { useOrdemMenu, ordenarMenu, useArrasteLista, moverItem, chaveMenu } from "@/components/MenuOrdem";
import { Search, RotateCcw, FlaskConical, DatabaseBackup, ShieldCheck, TrendingUp, ListChecks } from "lucide-react";
import { useTicketsResumo } from "@/components/AvalTickets";
import ErrorBoundary from "@/components/ErrorBoundary";
import { useEspelhoAtivo } from "@/lib/espelho";

export const NAV = [
  { to: "/", label: "Painel", icon: LayoutDashboard, perm: "painel.ver" },
  { to: "/espelho", label: "Espelho", icon: Grid3x3, perm: "espelho.ver", espelho: true },
  { to: "/leads", label: "Leads", icon: Inbox, perm: ["leads.gerenciar", "leads.ver"] },
  { to: "/agenda", label: "Agenda", icon: CalendarDays, perm: "agenda.ver" },
  { to: "/cadencia", label: "Cadência e Programação do dia", icon: ListChecks, perm: ["leads.ver", "leads.gerenciar"] },
  { to: "/escala", label: "Escala de plantões", icon: CalendarCheck, perm: ["escala.ver", "escala.geral"] },
  { to: "/roleta", label: "Roleta", icon: Shuffle, perm: ["roleta.gerenciar", "roleta.plantao", "roleta.ordem"] },
  { to: "/solicitacoes", label: "Solicitações", icon: Send, perm: ["solicitacoes.atender", "orcamento.solicitar"] },
  { to: "/orcamentos", label: "Simulações", icon: Calculator, perm: "orcamento.criar" },
  { to: "/reservas", label: "Reservas", icon: CalendarClock, perm: "reserva.criar" },
  { to: "/propostas", label: "Propostas", icon: FileSignature, perm: "propostas.emitir" },
  { to: "/minhas-vendas", label: "Minhas Vendas", icon: FileSignature, perm: "vendas.minhas" },
  { to: "/meu-extrato", label: "Meus Boletos e Comissões", icon: Calculator, perm: "vendas.minhas" },
  { to: "/boletos", label: "Boletos a Gerar", icon: FileSpreadsheet, perm: ["boletos.solicitar", "boletos.aprovar"] },
  { to: "/contas-a-pagar", label: "Contas a Pagar – Comissões", icon: Calculator, perm: "comissoes.gerenciar" },
  { to: "/imoveis", label: "Imóveis de terceiros", icon: Home, perm: "imoveis.ver" },
  { to: "/pessoas", label: "Clientes e Proprietários", icon: Users, perm: "pessoas.ver" },
  { to: "/autocadastros", label: "Autocadastros", icon: Users, perm: "pessoas.editar" },
  { to: "/meu-crm", label: "Meu CRM", icon: UserRound, perm: ["leads.ver", "leads.gerenciar"] },
  { to: "/avaliacoes", label: "Avaliações", icon: ClipboardCheck, perm: "avaliacoes.ver" },
  { to: "/flyers", label: "Flyers", icon: Inbox, perm: ["leads.ver", "leads.gerenciar"] },
  { to: "/mensagens-padrao", label: "Mensagens padrão", icon: Send, perm: ["leads.ver", "leads.gerenciar"] },
  { to: "/chaves", label: "Chaves e Materiais", icon: KeyRound, perm: ["chaves.retirar", "chaves.controle", "materiais.retirar", "materiais.controle"] },
  { to: "/leads-descarte", label: "Leads para descarte", icon: UserRound, perm: ["leads.gerenciar"], roles: ["GERENTE", "ADMIN"] },
  { to: "/loteamentos", label: "Produtos", icon: MapPinned, perm: "loteamentos.ver" },
  { to: "/tabelas", label: "Tabelas de preços", icon: FileSpreadsheet, perm: "tabelas.gerenciar" },
  { to: "/usuarios", label: "Usuários", icon: UserCog, perm: "usuarios.gerenciar" },
  { to: "/equipe", label: "Minha equipe", icon: KeyRound, perm: ["usuarios.resetar_senha", "equipe.editar"] },
  { to: "/celulares", label: "Celulares registrados", icon: Smartphone, perm: ["integracoes.gerenciar", "equipe.editar"] },
  { to: "/mensagens-equipe", label: "Mensagens para a Equipe", icon: Activity, perm: "mensagens.equipe" },
  { to: "/mensagens-clientes", label: "Mensagens para Clientes", icon: Activity, perm: "mensagens.clientes" },
  { to: "/extracao/clientes", label: "Extração de Clientes", icon: FileSpreadsheet, perm: "extracao.usar", hideFor: ["SDR", "CORRETOR"] },
  { to: "/extracao/leads", label: "Extração de Leads", icon: FileSpreadsheet, perm: "extracao.usar" },
  { to: "/atividades", label: "Atividades", icon: Activity, perm: "notificacoes.ver" },
  { to: "/configuracoes", label: "Configurações", icon: Settings, perm: ["config.gerenciar", "config.equipe"] },
  { to: "/aprovacoes-usuarios", label: "Aprovações de usuários", icon: UserCog, perm: "usuarios.aprovar" },
  { to: "/versoes-app", label: "Versões do App", icon: Download, perm: "versoes.gerenciar" },
  { to: "/regressao", label: "Testes de regressão", icon: ClipboardCheck, perm: "regressao.rodar" },
  { to: "/dados-teste", label: "Dados de teste", icon: FlaskConical, perm: "dados_teste.gerenciar" },
  { to: "/painel-diretor", label: "Painel do Diretor", icon: TrendingUp, perm: [], roles: ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE"] },
  { to: "/backup", label: "Backup", icon: DatabaseBackup, perm: [], roles: ["ADMIN"] },
  { to: "/lgpd", label: "LGPD – acessos a dados", icon: ShieldCheck, perm: [], roles: ["ADMIN"] },
  { to: "/imobiliarias", label: "Imobiliárias", icon: Building2, perm: [], dono: true },
  { to: "/sobre", label: "Sobre", icon: Info, perm: [] },
  { to: "/integracoes", label: "Integrações", icon: Settings, perm: "integracoes.gerenciar" },
  { to: "/integracoes-captacao", label: "Integrações – Captação", icon: Settings, perm: "captacao.integracoes" },
  { to: "/triagem", label: "Triagem SDR", icon: Activity, perm: "triagem.atuar" },
  { to: "/links-contato", label: "Links de contato", icon: Activity, perm: "captacao.links" },
];

function Bellbox() {
  const [data, setData] = useState({ items: [], unread: 0 });
  const [open, setOpen] = useState(false);
  const load = () => api.get("/notifications", { params: { limit: 15 } }).then((r) => setData(r.data)).catch(() => {});
  useEffect(() => {
    load();
    const t = setInterval(load, 30000);
    window.addEventListener("notif-changed", load);
    return () => { clearInterval(t); window.removeEventListener("notif-changed", load); };
  }, []);
  useEffect(() => { if (navigator.setAppBadge) (data.unread ? navigator.setAppBadge(data.unread) : navigator.clearAppBadge()).catch(() => {}); }, [data.unread]); // contador no ícone do app
  const abrir = useAbrirNotif(() => setOpen(false));
  const readAll = async () => { await api.post("/notifications/read-all"); load(); };
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button data-testid="notif-bell" className="relative rounded-full p-2 hover:bg-secondary transition-colors">
          <Bell className="h-5 w-5" />
          {data.unread > 0 && (
            <span data-testid="notif-count" className="absolute -right-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-amber-500 px-1 text-[10px] font-bold text-white">
              {data.unread > 99 ? "99+" : data.unread}
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-96 p-0">
        <div className="flex items-center justify-between border-b px-4 py-3">
          <span className="font-display font-semibold">Notificações</span>
          <button data-testid="notif-read-all" onClick={readAll} className="text-xs text-primary hover:underline">Marcar todas como lidas</button>
        </div>
        <div className="max-h-96 overflow-auto">
          {data.items.length === 0 && <p className="p-6 text-center text-sm text-muted-foreground">Nenhuma notificação.</p>}
          {data.items.map((n) => <NotifItem key={n.id} n={n} onOpen={abrir} />)}
        </div>
        <NavLink to="/notificacoes" onClick={() => setOpen(false)} className="block border-t px-4 py-2 text-center text-sm font-semibold text-primary hover:bg-secondary" data-testid="notif-ver-todas">Ver todas</NavLink>
      </PopoverContent>
    </Popover>
  );
}

/** Botão "Voltar" acima de todas as telas: volta para a tela anterior; sem histórico (link aberto direto), vai ao Painel. */
function VoltarTela({ loc, go }) {
  const temHistorico = loc.key !== "default" && (window.history.state?.idx ?? 1) > 0;
  if (!temHistorico && loc.pathname === "/") return null;
  return (
    <button type="button" onClick={() => (temHistorico ? go(-1) : go("/"))} title="Voltar para a tela anterior" data-testid="voltar-tela"
      className="mb-4 inline-flex items-center gap-1.5 rounded-full border bg-card px-3 py-1.5 text-sm font-medium text-muted-foreground shadow-sm hover:bg-secondary hover:text-foreground">
      <ArrowLeft className="h-4 w-4" />Voltar
    </button>
  );
}

export default function Layout({ children }) {
  const { user, can, logout, meta } = useAuth();
  const [open, setOpen] = useState(false);
  const [rec, setRec] = useState(!!user?.prefs?.menu?.recolhido);
  const [hover, setHover] = useState(false);
  const mini = rec && !hover;
  const fixar = () => { const v = !rec; setRec(v); setHover(false); api.put("/me/prefs/menu", { recolhido: v }).catch(() => {}); };
  const loc = useLocation();
  useEffect(() => setOpen(false), [loc.pathname]);
  const espelhoAtivo = useEspelhoAtivo(!!user && can("espelho.ver"));
  const items = NAV.filter((n) => (!n.espelho || espelhoAtivo) && ([].concat(n.perm).length === 0 || [].concat(n.perm).some(can)) && ![].concat(n.hideFor || []).includes(user?.role) && (!n.roles || n.roles.includes(user?.role)) && (!n.dono || user?.dono_imobi360));
  const [ordemMenu, salvarMenu] = useOrdemMenu(user, "web");
  const vis = ordenarMenu(items, ordemMenu);
  const dnd = useArrasteLista((de, para) => salvarMenu(moverItem(vis, de, para).map(chaveMenu)));
  const [filtro, setFiltro] = useState("");
  const termo = norm(filtro).trim();
  const filtrados = termo ? vis.filter((n) => norm(n.label).includes(termo)) : null;
  const go = useNavigate();
  const [titulo, setTitulo] = useState("");
  const tk = useTicketsResumo();
  useEffect(() => {
    setTitulo(window.__tituloTela || "");
    const h = (e) => setTitulo(e.detail || "");
    window.addEventListener("titulo-tela", h);
    return () => window.removeEventListener("titulo-tela", h);
  }, []);
  const side = (
    <nav className="flex flex-col gap-1" {...dnd.cont} data-testid="menu-itens">
      <div className={`mb-2 flex items-center gap-2 rounded-lg bg-white/10 px-3 py-2 ring-1 ring-white/10 focus-within:ring-amber-400 ${mini ? "lg:hidden" : ""}`} data-testid="menu-busca">
        <Search className="h-4 w-4 shrink-0 text-emerald-50/60" />
        <input value={filtro} onChange={(e) => setFiltro(e.target.value)} placeholder="Buscar função..." className="w-full min-w-0 bg-transparent text-sm text-white placeholder:text-emerald-50/50 outline-none" data-testid="menu-busca-input"
          onKeyDown={(e) => { if (e.key === "Escape") setFiltro(""); if (e.key === "Enter" && filtrados?.length) { go(filtrados[0].to); setFiltro(""); } }} />
        {filtro && <button type="button" onClick={() => setFiltro("")} title="Limpar busca" className="text-emerald-50/60 hover:text-white" data-testid="menu-busca-limpar"><X className="h-4 w-4" /></button>}
      </div>
      {filtrados && !filtrados.length && <p className="px-3 py-2 text-sm text-emerald-50/60" data-testid="menu-busca-vazio">Nenhuma função encontrada</p>}
      {(filtrados || vis).map(({ to, label, icon: I }, i) => {
        const { extra, ...ip } = filtrados ? { extra: "" } : dnd.item(i);
        return (
          <NavLink key={to} to={to} end={to === "/"} title={filtrados ? label : `${label} (clique e segure para mudar a ordem)`} onClick={() => setFiltro("")} data-testid={`nav-${to.replace("/", "") || "painel"}`} {...ip}
            className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${isActive ? "bg-emerald-50 text-emerald-900 ring-1 ring-emerald-200" : "text-emerald-50/80 hover:bg-white/10 hover:text-white"}${extra}`}>
            <I className="h-4 w-4 shrink-0" /> <span className={mini ? "lg:hidden" : ""}>{label}</span>
            {to === "/avaliacoes" && tk.abertos > 0 && <span className={`ml-auto rounded-full px-1.5 text-[10px] font-bold text-white ${tk.atrasados ? "bg-red-600" : "bg-amber-500"}`} data-testid="nav-avaliacoes-badge">{tk.abertos}</span>}
          </NavLink>
        );
      })}
      {!filtrados && dnd.fimLinha(vis.length) && <div className="h-0.5 rounded bg-amber-400" data-testid="menu-ordem-fim" />}
      {dnd.arr && <p className="px-3 text-[11px] text-amber-300" data-testid="menu-ordem-dica">Arraste e solte na posição desejada</p>}
      <p className="mt-4 px-3 text-[10px] font-semibold uppercase tracking-widest text-emerald-50/50">Conta</p>
      {ordemMenu.length > 0 && <button type="button" onClick={() => salvarMenu(null)} title="Restaurar ordem padrão do menu" className="flex items-center gap-3 rounded-lg px-3 py-2 text-left text-xs font-semibold uppercase text-amber-300 hover:bg-white/10" data-testid="menu-ordem-restaurar"><RotateCcw className="h-4 w-4 shrink-0" /><span className={mini ? "lg:hidden" : ""}>Restaurar ordem padrão do menu</span></button>}
      <AtualizarVersaoBtn className="flex items-center gap-3 rounded-lg px-3 py-2 text-left text-sm font-medium text-emerald-50/80 transition-colors hover:bg-white/10 hover:text-white" />
    </nav>
  );
  return (
    <div className={`min-h-screen ${rec ? "lg:pl-16" : "lg:pl-64"}`}>
      <aside onMouseEnter={() => rec && setHover(true)} onMouseLeave={() => setHover(false)} data-testid="menu-lateral" data-recolhido={rec ? "1" : "0"}
        className={`grain fixed inset-y-0 left-0 z-40 w-64 overflow-y-auto bg-[#0B3B27] p-4 text-white transition-[transform,width] lg:translate-x-0 ${mini ? "lg:w-16 lg:px-2" : ""} ${rec && hover ? "lg:shadow-2xl" : ""} ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <button onClick={fixar} className="absolute right-2 top-2 hidden rounded p-1 text-emerald-50/80 hover:bg-white/10 lg:block" title={rec ? "Expandir menu" : "Recolher menu"} data-testid="menu-recolher">{rec ? <ChevronsRight className="h-4 w-4" /> : <ChevronsLeft className="h-4 w-4" />}</button>
        <div className={`mb-8 flex items-center justify-between ${mini ? "lg:mt-6" : ""}`}>
          <div className="flex items-center gap-2">
            <Logo escuro className="h-9 max-w-[56px]" fallback={<img src="/icon-192.png" alt="Imobi360" className="h-9 w-9 rounded-lg" />} testid="menu-logo" />
            <div className={mini ? "lg:hidden" : ""}>
              <p className="font-display text-lg font-bold leading-none">Imobi360</p>
              <p className="text-[11px] tracking-[0.2em] text-amber-400" data-testid="menu-imobiliaria-nome">{user?.imobiliaria_nome || <MarcaTxt />}</p>
            </div>
          </div>
          <button className="lg:hidden" onClick={() => setOpen(false)}><X className="h-5 w-5" /></button>
        </div>
        {side}
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={() => setOpen(false)} />}
      <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b bg-background/80 px-4 backdrop-blur-xl sm:px-8">
        <button className="lg:hidden" data-testid="mobile-menu-btn" onClick={() => setOpen(true)}><Menu className="h-5 w-5" /></button>
        <div className="flex items-center gap-3 text-sm text-muted-foreground"><span className="hidden lg:inline">{new Date().toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" })}</span>
          {titulo && <span className="shrink-0 whitespace-nowrap rounded-full bg-primary px-3 py-0.5 font-display text-xs font-bold sm:text-sm uppercase tracking-wide text-primary-foreground" data-testid="header-titulo-tela">{titulo}</span>}</div>
        <div className="flex items-center gap-1 sm:gap-2">
          <BuscaSistema nav={items} uid={user.id} pode={(o) => [].concat(o.perm).length === 0 || [].concat(o.perm).some(can)} />
          <InstalarAppBtn />
          <PushToggle />
          <Bellbox />
          <NavLink to="/perfil" data-testid="nav-perfil" className="flex items-center gap-2 rounded-full border bg-card p-1 hover:bg-secondary sm:pr-3">
            {user.photo_id ? <img src={fileUrl(user.photo_id)} alt="" className="h-7 w-7 rounded-full object-cover" /> : <span className="grid h-7 w-7 place-items-center rounded-full bg-primary text-xs font-bold text-white">{user.name[0]}</span>}
            <span className="hidden text-sm font-medium sm:block">{user.name.split(" ")[0]}</span>
            <span className="hidden rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800 sm:inline" data-testid="user-role-badge">{meta?.role_label?.[user.perfil || user.role] || user.role}</span>
          </NavLink>
          <button onClick={logout} data-testid="logout-btn" className="rounded-full p-2 hover:bg-secondary" title="Sair"><LogOut className="h-4 w-4" /></button>
        </div>
      </header>
      <PendenciasOffline />
      <EscolhaWhats />
      <PermissaoExplica />
      <AvisoVersao />
      <NovidadesJanela />
      <NotifPrompt />
      <NovaVersao />
      <OfertaInstalacao />
      <main className="mx-auto max-w-[1400px] px-4 py-6 sm:px-8 sm:py-8"><VoltarTela loc={loc} go={go} /><ErrorBoundary key={loc.pathname}>{children}</ErrorBoundary><OfertaBiometria /></main>
      <footer className="px-4 pb-6 text-center text-xs text-muted-foreground sm:px-8" data-testid="rodape-versao"><NavLink to="/sobre" className="hover:underline">Imobi360 – {user?.imobiliaria_nome || <MarcaTxt />} · versão <span data-testid="rodape-versao-numero">{APP_VERSION}</span></NavLink></footer>
    </div>
  );
}
