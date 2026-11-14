import { useEffect, useState } from "react";
import { NavLink, useNavigate, useLocation } from "react-router-dom";
import { LayoutDashboard, Grid3x3, Calculator, CalendarClock, Users, Building2, MapPinned, FileSpreadsheet, UserCog, Settings, Activity, Bell, LogOut, Menu, X, UserRound, Download, FileSignature, Home, KeyRound, Inbox, CalendarDays, Shuffle, Send, CalendarCheck, Info } from "lucide-react";
import { Logo } from "@/components/Marca";
import AvisoVersao, { WEB_VERSAO_KEY } from "@/components/AvisoVersao";
import PushToggle from "@/components/PushToggle";
import { useAuth } from "@/context/Auth";
import { api, fmtDateTime, fileUrl } from "@/lib/api";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Button } from "@/components/ui/button";
import { OfertaBiometria } from "@/components/Biometria";

const NAV = [
  { to: "/", label: "Painel", icon: LayoutDashboard, perm: "painel.ver" },
  { to: "/espelho", label: "Espelho", icon: Grid3x3, perm: "espelho.ver" },
  { to: "/leads", label: "Leads", icon: Inbox, perm: ["leads.gerenciar", "leads.ver"] },
  { to: "/agenda", label: "Agenda", icon: CalendarDays, perm: "agenda.ver" },
  { to: "/escala", label: "Escala de plantões", icon: CalendarCheck, perm: "escala.ver" },
  { to: "/roleta", label: "Roleta", icon: Shuffle, perm: "roleta.gerenciar" },
  { to: "/solicitacoes", label: "Solicitações", icon: Send, perm: ["solicitacoes.atender", "orcamento.solicitar"] },
  { to: "/orcamentos", label: "Orçamentos", icon: Calculator, perm: "orcamento.criar" },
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
  { to: "/loteamentos", label: "Loteamentos", icon: MapPinned, perm: "loteamentos.ver" },
  { to: "/tabelas", label: "Tabelas de preços", icon: FileSpreadsheet, perm: "tabelas.gerenciar" },
  { to: "/usuarios", label: "Usuários", icon: UserCog, perm: "usuarios.gerenciar" },
  { to: "/equipe", label: "Minha equipe", icon: KeyRound, perm: ["usuarios.resetar_senha", "equipe.editar"] },
  { to: "/mensagens-equipe", label: "Mensagens para a Equipe", icon: Activity, perm: "mensagens.equipe" },
  { to: "/mensagens-clientes", label: "Mensagens para Clientes", icon: Activity, perm: "mensagens.clientes" },
  { to: "/extracao/clientes", label: "Extração de Clientes", icon: FileSpreadsheet, perm: "extracao.usar", hideFor: "SDR" },
  { to: "/extracao/leads", label: "Extração de Leads", icon: FileSpreadsheet, perm: "extracao.usar" },
  { to: "/atividades", label: "Atividades", icon: Activity, perm: "notificacoes.ver" },
  { to: "/configuracoes", label: "Configurações", icon: Settings, perm: "config.gerenciar" },
  { to: "/aprovacoes-usuarios", label: "Aprovações de usuários", icon: UserCog, perm: "usuarios.aprovar" },
  { to: "/versoes-app", label: "Versões do App", icon: Download, perm: "versoes.gerenciar" },
  { to: "/sobre", label: "Sobre", icon: Info, perm: [] },
  { to: "/integracoes", label: "Integrações", icon: Settings, perm: "integracoes.gerenciar" },
];

function Bellbox() {
  const [data, setData] = useState({ items: [], unread: 0 });
  const nav = useNavigate();
  const load = () => api.get("/notifications").then((r) => setData(r.data)).catch(() => {});
  useEffect(() => {
    load();
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
  }, []);
  const readAll = async () => {
    await api.post("/notifications/read-all");
    load();
  };
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button data-testid="notif-bell" className="relative rounded-full p-2 hover:bg-secondary transition-colors">
          <Bell className="h-5 w-5" />
          {data.unread > 0 && (
            <span data-testid="notif-count" className="absolute -right-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-amber-500 px-1 text-[10px] font-bold text-white">
              {data.unread}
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
          {data.items.map((n) => (
            <div key={n.id} role="button" onClick={() => n.link && nav(n.link)} className={`block w-full cursor-pointer border-b px-4 py-3 text-left hover:bg-secondary/60 ${n.read ? "" : "bg-emerald-50/70"}`} data-testid={`notif-item-${n.id}`}>
              <p className="text-sm font-semibold">{n.title}</p>
              <p className="text-xs text-muted-foreground">{n.message}</p>
              {n.telefone && <div className="mt-1.5 flex gap-2" onClick={(e) => e.stopPropagation()}>
                <a href={`tel:+${n.telefone}`} className="rounded-full border px-2 py-0.5 text-[11px] font-semibold" data-testid={`notif-ligar-${n.id}`}>Ligar</a>
                <a href={`https://wa.me/${n.telefone}`} target="_blank" rel="noreferrer" className="rounded-full bg-[#1fa855] px-2 py-0.5 text-[11px] font-semibold text-white" data-testid={`notif-whats-${n.id}`}>WhatsApp</a>
              </div>}
              <p className="mt-1 text-[10px] text-muted-foreground">{fmtDateTime(n.created_at)}</p>
            </div>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}

function InstallBtn() {
  const [ev, setEv] = useState(null);
  useEffect(() => {
    const h = (e) => { e.preventDefault(); setEv(e); };
    window.addEventListener("beforeinstallprompt", h);
    return () => window.removeEventListener("beforeinstallprompt", h);
  }, []);
  if (!ev) return null;
  return (
    <Button size="sm" variant="outline" data-testid="pwa-install-btn" onClick={() => ev.prompt()} className="hidden sm:inline-flex">
      <Download className="mr-1 h-4 w-4" /> Instalar app
    </Button>
  );
}

export default function Layout({ children }) {
  const { user, can, logout, meta } = useAuth();
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  useEffect(() => setOpen(false), [loc.pathname]);
  const items = NAV.filter((n) => ([].concat(n.perm).length === 0 || [].concat(n.perm).some(can)) && n.hideFor !== user?.role);
  const side = (
    <nav className="flex flex-col gap-1">
      {items.map(({ to, label, icon: I }) => (
        <NavLink key={to} to={to} end={to === "/"} data-testid={`nav-${to.replace("/", "") || "painel"}`}
          className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${isActive ? "bg-emerald-50 text-emerald-900 ring-1 ring-emerald-200" : "text-emerald-50/80 hover:bg-white/10 hover:text-white"}`}>
          <I className="h-4 w-4" /> {label}
        </NavLink>
      ))}
    </nav>
  );
  return (
    <div className="min-h-screen lg:pl-64">
      <aside className={`grain fixed inset-y-0 left-0 z-40 w-64 overflow-y-auto bg-[#0B3B27] p-4 text-white transition-transform lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="mb-8 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Logo escuro className="h-9 max-w-[56px]" fallback={<img src="/icon.svg" alt="" className="h-9 w-9" />} testid="menu-logo" />
            <div>
              <p className="font-display text-lg font-bold leading-none">Central de Vendas</p>
              <p className="text-[11px] tracking-[0.2em] text-amber-400">LUH IMÓVEIS</p>
            </div>
          </div>
          <button className="lg:hidden" onClick={() => setOpen(false)}><X className="h-5 w-5" /></button>
        </div>
        {side}
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={() => setOpen(false)} />}
      <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b bg-background/80 px-4 backdrop-blur-xl sm:px-8">
        <button className="lg:hidden" data-testid="mobile-menu-btn" onClick={() => setOpen(true)}><Menu className="h-5 w-5" /></button>
        <div className="hidden text-sm text-muted-foreground lg:block">{new Date().toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" })}</div>
        <div className="flex items-center gap-2">
          <InstallBtn />
          <PushToggle />
          {can("notificacoes.ver") && <Bellbox />}
          <NavLink to="/perfil" data-testid="nav-perfil" className="flex items-center gap-2 rounded-full border bg-card py-1 pl-1 pr-3 hover:bg-secondary">
            {user.photo_id ? <img src={fileUrl(user.photo_id)} alt="" className="h-7 w-7 rounded-full object-cover" /> : <span className="grid h-7 w-7 place-items-center rounded-full bg-primary text-xs font-bold text-white">{user.name[0]}</span>}
            <span className="hidden text-sm font-medium sm:block">{user.name.split(" ")[0]}</span>
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800" data-testid="user-role-badge">{meta?.role_label?.[user.perfil || user.role] || user.role}</span>
          </NavLink>
          <button onClick={logout} data-testid="logout-btn" className="rounded-full p-2 hover:bg-secondary" title="Sair"><LogOut className="h-4 w-4" /></button>
        </div>
      </header>
      <AvisoVersao />
      <main className="mx-auto max-w-[1400px] px-4 py-6 sm:px-8 sm:py-8">{children}<OfertaBiometria /></main>
      <footer className="px-4 pb-6 text-center text-xs text-muted-foreground sm:px-8" data-testid="rodape-versao"><NavLink to="/sobre" className="hover:underline">Central de Vendas – LUH Imóveis · versão {localStorage.getItem(WEB_VERSAO_KEY) || "—"}</NavLink></footer>
    </div>
  );
}
