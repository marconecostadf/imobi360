import { Link } from "react-router-dom";
import { ArrowRight, Users, Shuffle, FileSignature, CalendarDays, Smartphone, ShieldCheck, Calculator, BellRing } from "lucide-react";

const HERO = "https://static.prod-images.emergentagent.com/jobs/c0ed8e16-edb0-4c57-bc3e-069d385d79f3/images/0e42db88f6e9100077608499b15b521d1b9216d7248653033fe343ff9106ac02.jpeg";

const RECURSOS = [
  { i: Shuffle, t: "Leads e roleta", d: "Distribuição automática entre os corretores do plantão, com alarmes e redistribuição quando ninguém atende." },
  { i: Calculator, t: "Orçamentos e propostas", d: "Espelho de vendas, cenários de pagamento e propostas com numeração própria da sua imobiliária." },
  { i: FileSignature, t: "Contratos e assinatura", d: "Pré-contrato e contrato de intermediação gerados na hora e assinados pelo WhatsApp." },
  { i: CalendarDays, t: "Escala de plantão", d: "Monte, publique e ajuste a escala da equipe, com lembretes e alerta de conflitos." },
  { i: Users, t: "Equipe e aprovações", d: "Link de convite para novos corretores, perfis por cargo e aprovação pelo gerente." },
  { i: BellRing, t: "Comissões e avisos", d: "Extrato do corretor, cobranças e notificações no celular para ninguém perder prazo." },
];

const PASSOS = [
  ["Cadastre a imobiliária", "Nome, CNPJ e o responsável. Leva dois minutos."],
  ["Aprovação do Imobi360", "Conferimos o cadastro e liberamos o acesso por e-mail."],
  ["Monte sua equipe", "Coloque sua logo, seus produtos e envie o link de convite aos corretores."],
];

const Recurso = ({ i: I, t, d, n }) => (
  <div className="group rise border-t border-emerald-950/15 pt-6" style={{ animationDelay: `${n * 70}ms` }} data-testid={`imobi360-recurso-${n}`}>
    <I className="mb-4 h-6 w-6 text-emerald-800 transition-transform duration-300 group-hover:-translate-y-1" />
    <h3 className="font-display text-lg font-semibold text-emerald-950">{t}</h3>
    <p className="mt-2 text-sm leading-relaxed text-emerald-950/70">{d}</p>
  </div>
);

const Cta = ({ testid, claro }) => (
  <Link to="/cadastro-imobiliaria" data-testid={testid}
    className={`inline-flex items-center gap-2 rounded-full px-7 py-3.5 text-sm font-semibold transition-colors duration-200 ${claro ? "bg-amber-300 text-emerald-950 hover:bg-amber-200" : "bg-emerald-900 text-amber-50 hover:bg-emerald-800"}`}>
    Cadastrar minha imobiliária <ArrowRight className="h-4 w-4" />
  </Link>
);

export default function Imobi360() {
  return (
    <div className="min-h-screen bg-[#f6f1e7] text-emerald-950" data-testid="imobi360-page">
      <section className="relative isolate overflow-hidden bg-emerald-950 text-amber-50">
        <img src={HERO} alt="Loteamento visto do alto" className="absolute inset-0 -z-10 h-full w-full object-cover opacity-45" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-emerald-950 via-emerald-950/80 to-transparent" />
        <nav className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
          <span className="font-display text-2xl font-bold tracking-tight" data-testid="imobi360-logo">imobi<span className="text-amber-300">360</span></span>
          <Link to="/login" className="text-sm font-semibold text-amber-50/80 hover:text-amber-50" data-testid="imobi360-entrar">Entrar</Link>
        </nav>
        <div className="mx-auto max-w-6xl px-6 pb-28 pt-16 sm:pt-24">
          <p className="rise mb-5 text-xs font-semibold uppercase tracking-[0.3em] text-amber-300">Para imobiliárias e loteadoras</p>
          <h1 className="rise max-w-3xl font-display text-4xl font-bold leading-[1.05] sm:text-5xl lg:text-6xl" style={{ animationDelay: "80ms" }}>
            Toda a operação da sua imobiliária, do lead ao contrato assinado.
          </h1>
          <p className="rise mt-6 max-w-xl text-base text-amber-50/80 md:text-lg" style={{ animationDelay: "160ms" }}>
            O Imobi360 junta roleta de leads, plantão, orçamentos, propostas, contratos e comissões em um só lugar — no computador e no celular da equipe.
          </p>
          <div className="rise mt-10 flex flex-wrap items-center gap-5" style={{ animationDelay: "240ms" }}>
            <Cta testid="imobi360-cta-topo" claro />
            <span className="text-sm text-amber-50/70">Cada imobiliária com seus dados, sua marca e sua numeração.</span>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-24">
        <h2 className="max-w-xl font-display text-base font-semibold uppercase tracking-[0.2em] text-emerald-800 md:text-lg">O que vem pronto</h2>
        <div className="mt-12 grid gap-x-12 gap-y-14 sm:grid-cols-2 lg:grid-cols-3">
          {RECURSOS.map((r, n) => <Recurso key={r.t} {...r} n={n} />)}
        </div>
      </section>

      <section className="bg-emerald-900 text-amber-50">
        <div className="mx-auto grid max-w-6xl gap-12 px-6 py-24 lg:grid-cols-[1fr_1.4fr]">
          <div>
            <h2 className="font-display text-base font-semibold uppercase tracking-[0.2em] text-amber-300 md:text-lg">Seus dados, só seus</h2>
            <p className="mt-6 font-display text-3xl font-semibold leading-tight">Cada imobiliária trabalha separada: leads, corretores, clientes e plantões nunca se misturam.</p>
          </div>
          <div className="grid gap-8 sm:grid-cols-2">
            {[[ShieldCheck, "Separação no servidor", "O acesso é bloqueado na origem, não só escondido na tela."], [Smartphone, "Web e app instalado", "A equipe usa no computador e no celular, com notificações."],
              [FileSignature, "Sua marca nos links", "Orçamentos, assinaturas e cadastros mostram o nome e a logo da sua imobiliária."], [Users, "Convite próprio", "Novos corretores entram direto na sua equipe pelo seu link."]].map(([I, t, d]) => (
              <div key={t} className="rounded-2xl border border-amber-50/15 bg-emerald-950/40 p-6 backdrop-blur-md" data-testid={`imobi360-pilar-${t.split(" ")[0].toLowerCase()}`}>
                <I className="mb-3 h-5 w-5 text-amber-300" /><h3 className="font-semibold">{t}</h3><p className="mt-1 text-sm text-amber-50/70">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-24">
        <h2 className="font-display text-base font-semibold uppercase tracking-[0.2em] text-emerald-800 md:text-lg">Como começar</h2>
        <ol className="mt-12 grid gap-10 md:grid-cols-3">
          {PASSOS.map(([t, d], n) => (
            <li key={t} data-testid={`imobi360-passo-${n + 1}`}>
              <span className="font-mono text-5xl font-bold text-amber-500/80">0{n + 1}</span>
              <h3 className="mt-3 font-display text-xl font-semibold">{t}</h3>
              <p className="mt-2 text-sm text-emerald-950/70">{d}</p>
            </li>
          ))}
        </ol>
        <div className="mt-20 flex flex-col items-start justify-between gap-6 rounded-3xl bg-amber-200/60 p-10 md:flex-row md:items-center">
          <p className="max-w-lg font-display text-2xl font-semibold">Pronto para colocar sua imobiliária no Imobi360?</p>
          <Cta testid="imobi360-cta-final" />
        </div>
      </section>

      <footer className="border-t border-emerald-950/10 px-6 py-8 text-center text-xs text-emerald-950/60" data-testid="imobi360-footer">
        Imobi360 · <Link to="/login" className="hover:underline">Entrar no sistema</Link> · <Link to="/termos" className="hover:underline">Termos</Link> · <Link to="/privacidade" className="hover:underline">Privacidade</Link>
      </footer>
    </div>
  );
}
