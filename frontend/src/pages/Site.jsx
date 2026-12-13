import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { MessageCircle, MapPin, BedDouble, Car, Ruler, Search, Phone, Mail, Share2, ChevronLeft, ChevronRight, Star, X } from "lucide-react";

// SITE DA IMOBILIÁRIA: vitrine pública alimentada direto pelo cadastro do IMOBI360.
// No domínio da imobiliária ele abre na raiz ("/"); dentro do sistema dá para ver em /site.
const B = process.env.REACT_APP_BACKEND_URL;
const foto = (id) => (id ? `${B}/api/public/files/${id}` : null);
const brl = (v) => (v == null || isNaN(v) ? null : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }));
const qs = () => {
  const p = new URLSearchParams({ h: window.location.hostname });
  const imob = new URLSearchParams(window.location.search).get("imob");
  if (imob) p.set("imob", imob);
  return p.toString();
};
const get = (path) => fetch(`${B}/api/public/site${path}?${qs()}`).then(async (r) => { if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Erro"); return r.json(); });
const waLink = (tel, msg) => { let d = String(tel || "").replace(/\D/g, ""); if (!d) return null; if (!d.startsWith("55") || d.length <= 11) d = "55" + d; return `https://wa.me/${d}?text=${encodeURIComponent(msg || "")}`; };

export const SiteBase = (raiz) => (raiz ? "" : "/site");
const href = (base, x) => `${base}/${x.tipo_item === "produto" ? "empreendimento" : "imovel"}/${x.tipo_item === "produto" ? x.id : x.codigo || x.id}/${x.slug || ""}`;

function useTitulo(t) { useEffect(() => { if (t) document.title = t; }, [t]); }

function Topo({ emp, base }) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur" data-testid="site-topo">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4">
        <Link to={base || "/"} className="flex items-center gap-3" data-testid="site-logo">
          <img src={`${B}/api/public/logo?imob=${emp.imobiliaria_id || ""}`} alt={emp.nome} className="h-11 max-w-[160px] object-contain" />
        </Link>
        <nav className="hidden items-center gap-6 text-sm font-semibold text-slate-700 sm:flex">
          <Link to={base || "/"} className="hover:text-[var(--cor)]">Imóveis</Link>
          <a href="#sobre" className="hover:text-[var(--cor)]">A imobiliária</a>
          <a href="#contato" className="hover:text-[var(--cor)]">Fale conosco</a>
        </nav>
        {emp.whatsapp && <a href={waLink(emp.whatsapp, "Olá! Vim pelo site.")} target="_blank" rel="noreferrer" className="flex items-center gap-2 rounded-full bg-[#25D366] px-4 py-2 text-sm font-bold text-white" data-testid="site-whats-topo"><MessageCircle className="h-4 w-4" /><span className="hidden sm:inline">WhatsApp</span></a>}
      </div>
    </header>
  );
}

function Rodape({ emp }) {
  return (
    <footer id="contato" className="mt-16 bg-slate-900 text-slate-300" data-testid="site-rodape">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:grid-cols-3">
        <div id="sobre">
          <p className="text-lg font-bold text-white">{emp.nome}</p>
          {emp.creci && <p className="text-sm">CRECI {emp.creci}</p>}
          {emp.sobre && <p className="mt-3 whitespace-pre-line text-sm">{emp.sobre}</p>}
        </div>
        <div className="space-y-2 text-sm">
          <p className="font-semibold text-white">Atendimento</p>
          {emp.whatsapp && <a href={waLink(emp.whatsapp, "Olá! Vim pelo site.")} className="flex items-center gap-2 hover:text-white"><MessageCircle className="h-4 w-4" />{fone(emp.whatsapp)}</a>}
          {emp.telefone && emp.telefone !== emp.whatsapp && <a href={`tel:${emp.telefone}`} className="flex items-center gap-2 hover:text-white"><Phone className="h-4 w-4" />{fone(emp.telefone)}</a>}
          {emp.email && <a href={`mailto:${emp.email}`} className="flex items-center gap-2 hover:text-white"><Mail className="h-4 w-4" />{emp.email}</a>}
        </div>
        <div className="text-sm">{emp.endereco && <p className="flex gap-2"><MapPin className="mt-0.5 h-4 w-4 shrink-0" />{emp.endereco}</p>}</div>
      </div>
      <p className="border-t border-slate-800 py-4 text-center text-xs text-slate-500">© {new Date().getFullYear()} {emp.nome}</p>
    </footer>
  );
}
const fone = (t) => { const d = String(t || "").replace(/\D/g, "").replace(/^55(?=\d{10,11}$)/, ""); return d.length === 11 ? `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}` : d.length === 10 ? `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}` : t; };

function Faixa({ x }) {
  if (x.vendido) return <div className="pointer-events-none absolute inset-0 overflow-hidden" data-testid="faixa-vendido"><div className="absolute left-[-40px] top-6 w-48 -rotate-45 bg-red-600 py-1.5 text-center text-sm font-black tracking-widest text-white shadow-lg">VENDIDO</div></div>;
  return (
    <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
      {x.destaque && <span className="flex items-center gap-1 rounded-full bg-amber-400 px-2.5 py-1 text-xs font-bold text-amber-950"><Star className="h-3 w-3 fill-current" />Destaque</span>}
      {x.etiqueta && <span className="rounded-full bg-[var(--cor)] px-2.5 py-1 text-xs font-bold text-white">{x.etiqueta}</span>}
      {x.reservado && <span className="rounded-full bg-orange-500 px-2.5 py-1 text-xs font-bold text-white">Reservado</span>}
    </div>
  );
}

function Card({ x, base }) {
  const v = brl(x.valor);
  return (
    <Link to={href(base, x)} className="group overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200 transition hover:-translate-y-0.5 hover:shadow-lg" data-testid={`site-card-${x.id}`}>
      <div className="relative aspect-[4/3] bg-slate-100">
        {x.foto_id ? <img src={foto(x.foto_id)} alt={x.titulo} loading="lazy" className={`h-full w-full object-cover ${x.vendido ? "grayscale-[60%]" : ""}`} /> : <div className="grid h-full place-items-center text-sm text-slate-400">Sem foto</div>}
        <Faixa x={x} />
      </div>
      <div className="space-y-1.5 p-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-[var(--cor)]">{x.tipo}{x.codigo ? ` · ${x.codigo}` : ""}</p>
        <h3 className="line-clamp-2 font-bold text-slate-900">{x.titulo}</h3>
        {(x.bairro || x.cidade) && <p className="flex items-center gap-1 text-sm text-slate-500"><MapPin className="h-3.5 w-3.5" />{[x.bairro, x.cidade].filter(Boolean).join(" – ")}</p>}
        <Atributos x={x} />
        <p className="pt-1 text-lg font-black text-slate-900">{x.vendido ? <span className="text-red-600">Vendido</span> : v ? <>{x.a_partir_de && <span className="text-xs font-semibold text-slate-500">a partir de </span>}{v}</> : <span className="text-base text-slate-600">Consulte o valor</span>}</p>
      </div>
    </Link>
  );
}

function Atributos({ x, grande }) {
  const it = [x.quartos && [BedDouble, `${x.quartos} quarto${x.quartos > 1 ? "s" : ""}`], x.vagas && [Car, `${x.vagas} vaga${x.vagas > 1 ? "s" : ""}`], x.area && [Ruler, `${Number(x.area).toLocaleString("pt-BR")} m²`]].filter(Boolean);
  if (!it.length) return null;
  return <div className={`flex flex-wrap gap-3 text-slate-600 ${grande ? "text-base" : "text-xs"}`}>{it.map(([I, t]) => <span key={t} className="flex items-center gap-1"><I className={grande ? "h-5 w-5" : "h-3.5 w-3.5"} />{t}</span>)}</div>;
}

function Moldura({ emp, base, children }) {
  useEffect(() => { document.documentElement.style.setProperty("--cor", emp?.cor || "#0f766e"); }, [emp?.cor]);
  if (!emp) return <div className="grid min-h-screen place-items-center text-slate-400">Carregando…</div>;
  return <div className="min-h-screen bg-slate-50" style={{ "--cor": emp.cor || "#0f766e" }}><Topo emp={emp} base={base} />{children}<Rodape emp={emp} />{emp.whatsapp && <a href={waLink(emp.whatsapp, "Olá! Vim pelo site.")} target="_blank" rel="noreferrer" className="fixed bottom-5 right-5 z-40 grid h-14 w-14 place-items-center rounded-full bg-[#25D366] text-white shadow-xl" aria-label="WhatsApp" data-testid="site-whats-flutuante"><MessageCircle className="h-7 w-7" /></a>}</div>;
}

export function SiteInicio({ raiz }) {
  const base = SiteBase(raiz);
  const [d, setD] = useState(null);
  const [erro, setErro] = useState("");
  const [sp, setSp] = useSearchParams();
  const f = { q: sp.get("q") || "", tipo: sp.get("tipo") || "", cidade: sp.get("cidade") || "", ate: sp.get("ate") || "" };
  const setF = (k, v) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); setSp(n, { replace: true }); };
  useEffect(() => { get("").then(setD).catch((e) => setErro(e.message)); }, []);
  const emp = d && { ...d.empresa, imobiliaria_id: d.imobiliaria_id };
  useTitulo(emp && `${emp.nome}${emp.titulo ? ` – ${emp.titulo}` : " – Imóveis à venda"}`);
  const itens = useMemo(() => d?.itens || [], [d]);
  const tipos = useMemo(() => [...new Set(itens.map((x) => x.tipo).filter(Boolean))].sort(), [itens]);
  const cidades = useMemo(() => [...new Set(itens.map((x) => x.cidade).filter(Boolean))].sort(), [itens]);
  const norm = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const lista = itens.filter((x) => (!f.tipo || x.tipo === f.tipo) && (!f.cidade || x.cidade === f.cidade) && (!f.ate || (x.valor && x.valor <= Number(f.ate)))
    && (!f.q || norm([x.titulo, x.bairro, x.cidade, x.codigo, x.tipo].join(" ")).includes(norm(f.q))));
  const destaques = itens.filter((x) => x.destaque && !x.vendido);
  const filtrando = f.q || f.tipo || f.cidade || f.ate;
  if (erro) return <div className="grid min-h-screen place-items-center p-6 text-center text-sm">{erro}</div>;
  const sel = "h-11 rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-[var(--cor)]";
  return (
    <Moldura emp={emp} base={base}>
      <section className="bg-[var(--cor)] text-white" data-testid="site-hero">
        <div className="mx-auto max-w-6xl px-4 py-12 sm:py-16">
          <h1 className="text-3xl font-black sm:text-4xl">{emp?.titulo || "Encontre o imóvel certo para você"}</h1>
          <p className="mt-2 text-white/85">{itens.filter((x) => !x.vendido).length} imóveis e empreendimentos disponíveis</p>
          <div className="mt-6 grid gap-2 rounded-2xl bg-white p-3 text-slate-900 shadow-xl sm:grid-cols-[1fr_auto_auto_auto]">
            <label className="relative"><Search className="absolute left-3 top-3 h-5 w-5 text-slate-400" /><input value={f.q} onChange={(e) => setF("q", e.target.value)} placeholder="Bairro, cidade, código…" className={`${sel} w-full pl-10`} data-testid="site-busca" /></label>
            <select value={f.tipo} onChange={(e) => setF("tipo", e.target.value)} className={sel} data-testid="site-filtro-tipo"><option value="">Todos os tipos</option>{tipos.map((t) => <option key={t}>{t}</option>)}</select>
            <select value={f.cidade} onChange={(e) => setF("cidade", e.target.value)} className={sel} data-testid="site-filtro-cidade"><option value="">Todas as cidades</option>{cidades.map((t) => <option key={t}>{t}</option>)}</select>
            <select value={f.ate} onChange={(e) => setF("ate", e.target.value)} className={sel} data-testid="site-filtro-valor"><option value="">Qualquer valor</option>{[150000, 250000, 400000, 600000, 1000000].map((v) => <option key={v} value={v}>até {brl(v)}</option>)}</select>
          </div>
        </div>
      </section>
      <main className="mx-auto max-w-6xl space-y-12 px-4 py-10">
        {!filtrando && destaques.length > 0 && (
          <section data-testid="site-destaques"><h2 className="mb-4 flex items-center gap-2 text-2xl font-black text-slate-900"><Star className="h-6 w-6 fill-amber-400 text-amber-400" />Destaques</h2>
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{destaques.map((x) => <Card key={x.tipo_item + x.id} x={x} base={base} />)}</div></section>
        )}
        <section data-testid="site-lista">
          <h2 className="mb-4 text-2xl font-black text-slate-900">{filtrando ? `${lista.length} resultado${lista.length === 1 ? "" : "s"}` : "Todos os imóveis"}</h2>
          {lista.length ? <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{lista.map((x) => <Card key={x.tipo_item + x.id} x={x} base={base} />)}</div>
            : <p className="rounded-2xl bg-white p-8 text-center text-slate-500 ring-1 ring-slate-200">{d ? "Nenhum imóvel encontrado com esses filtros." : "Carregando…"}</p>}
        </section>
      </main>
    </Moldura>
  );
}

function Galeria({ fotos, titulo, vendido }) {
  const [i, setI] = useState(0);
  const [cheia, setCheia] = useState(false);
  if (!fotos.length) return <div className="grid aspect-video place-items-center rounded-2xl bg-slate-200 text-slate-500">Sem fotos</div>;
  const mover = (n) => setI((i + n + fotos.length) % fotos.length);
  return (
    <div className="space-y-2" data-testid="site-galeria">
      <div className="relative aspect-video overflow-hidden rounded-2xl bg-slate-900">
        <img src={foto(fotos[i])} alt={titulo} className="h-full w-full cursor-zoom-in object-contain" onClick={() => setCheia(true)} />
        {vendido && <div className="pointer-events-none absolute left-[-50px] top-10 w-64 -rotate-45 bg-red-600 py-2 text-center text-lg font-black tracking-widest text-white shadow-lg">VENDIDO</div>}
        {fotos.length > 1 && <><button onClick={() => mover(-1)} className="absolute left-2 top-1/2 grid h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-white/85" aria-label="Anterior"><ChevronLeft /></button>
          <button onClick={() => mover(1)} className="absolute right-2 top-1/2 grid h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-white/85" aria-label="Próxima"><ChevronRight /></button>
          <span className="absolute bottom-2 right-3 rounded-full bg-black/60 px-2 py-0.5 text-xs text-white">{i + 1}/{fotos.length}</span></>}
      </div>
      {fotos.length > 1 && <div className="flex gap-2 overflow-x-auto pb-1">{fotos.map((f, n) => <button key={f} onClick={() => setI(n)} className={`h-16 w-24 shrink-0 overflow-hidden rounded-lg ring-2 ${n === i ? "ring-[var(--cor)]" : "ring-transparent"}`}><img src={foto(f)} alt="" loading="lazy" className="h-full w-full object-cover" /></button>)}</div>}
      {cheia && <div className="fixed inset-0 z-50 grid place-items-center bg-black/90 p-4" onClick={() => setCheia(false)}><button className="absolute right-4 top-4 text-white" aria-label="Fechar"><X className="h-8 w-8" /></button><img src={foto(fotos[i])} alt={titulo} className="max-h-full max-w-full object-contain" /></div>}
    </div>
  );
}

function FormContato({ x }) {
  const [f, setF] = useState({ nome: "", whatsapp: "", mensagem: "", lgpd: false, site: "" });
  const [env, setEnv] = useState(false);
  const [erro, setErro] = useState("");
  const [fim, setFim] = useState(null);
  const enviar = async (e) => {
    e.preventDefault(); setEnv(true); setErro("");
    try {
      const r = await fetch(`${B}/api/public/site/contato?${qs()}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...f, tipo_item: x.tipo_item, item_id: x.id }) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Não foi possível enviar");
      setFim(d);
      if (d.whatsapp) window.open(d.whatsapp, "_blank");
    } catch (er) { setErro(er.message); } finally { setEnv(false); }
  };
  const inp = "h-11 w-full rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-[var(--cor)]";
  if (fim) return <div className="space-y-3 text-sm" data-testid="site-contato-ok"><p className="font-semibold">Obrigado! {fim.corretor ? `Você vai falar com ${fim.corretor}.` : "Nossa equipe vai falar com você."}</p>{fim.whatsapp && <a href={fim.whatsapp} target="_blank" rel="noreferrer" className="flex h-11 items-center justify-center gap-2 rounded-xl bg-[#25D366] font-bold text-white"><MessageCircle className="h-5 w-5" />Abrir o WhatsApp</a>}</div>;
  return (
    <form onSubmit={enviar} className="space-y-3" data-testid="site-contato-form">
      <input required value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} placeholder="Seu nome" className={inp} data-testid="site-contato-nome" />
      <input required value={f.whatsapp} onChange={(e) => setF({ ...f, whatsapp: e.target.value })} placeholder="WhatsApp com DDD" inputMode="tel" className={inp} data-testid="site-contato-whats" />
      <textarea value={f.mensagem} onChange={(e) => setF({ ...f, mensagem: e.target.value })} placeholder="Mensagem (opcional)" rows={3} className="w-full rounded-xl border border-slate-300 p-3 text-sm outline-none focus:border-[var(--cor)]" />
      <input className="hidden" tabIndex={-1} autoComplete="off" value={f.site} onChange={(e) => setF({ ...f, site: e.target.value })} aria-hidden="true" />
      <label className="flex items-start gap-2 text-xs text-slate-600"><input type="checkbox" checked={f.lgpd} onChange={(e) => setF({ ...f, lgpd: e.target.checked })} className="mt-0.5" data-testid="site-contato-lgpd" />Autorizo o uso dos meus dados para o atendimento sobre este imóvel (LGPD).</label>
      {erro && <p className="text-sm text-red-600">{erro}</p>}
      <button disabled={env} className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#25D366] font-bold text-white disabled:opacity-60" data-testid="site-contato-enviar"><MessageCircle className="h-5 w-5" />{env ? "Enviando…" : "Falar no WhatsApp"}</button>
    </form>
  );
}

export function SiteItem({ raiz, tipo }) {
  const base = SiteBase(raiz);
  const { ref } = useParams();
  const [d, setD] = useState(null);
  const [erro, setErro] = useState("");
  const [emp, setEmp] = useState(null);
  useEffect(() => { setD(null); setErro(""); window.scrollTo(0, 0); get(`/${tipo}/${encodeURIComponent(ref)}`).then((r) => { setD(r); setEmp(r.empresa); }).catch((e) => { setErro(e.message); get("").then((r) => setEmp({ ...r.empresa, imobiliaria_id: r.imobiliaria_id })).catch(() => {}); }); }, [ref, tipo]);
  const x = d?.item;
  useTitulo(x && emp && `${x.titulo} – ${emp.nome}`);
  const compartilhar = () => { const u = window.location.href; if (navigator.share) navigator.share({ title: x.titulo, url: u }).catch(() => {}); else window.open(`https://wa.me/?text=${encodeURIComponent(`${x.titulo}\n${u}`)}`, "_blank"); };
  return (
    <Moldura emp={emp} base={base}>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Link to={base || "/"} className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-[var(--cor)]"><ChevronLeft className="h-4 w-4" />Todos os imóveis</Link>
        {erro ? <div className="rounded-2xl bg-white p-10 text-center ring-1 ring-slate-200" data-testid="site-item-indisponivel"><p className="text-lg font-bold">{erro}</p><Link to={base || "/"} className="mt-4 inline-block rounded-xl bg-[var(--cor)] px-5 py-3 font-bold text-white">Ver os imóveis disponíveis</Link></div>
          : !x ? <p className="py-20 text-center text-slate-400">Carregando…</p> : (
            <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_360px]" data-testid="site-item">
              <div className="min-w-0 space-y-6">
                <Galeria fotos={x.fotos || []} titulo={x.titulo} vendido={x.vendido} />
                <div>
                  <p className="text-sm font-semibold uppercase tracking-wide text-[var(--cor)]">{x.tipo}{x.codigo ? ` · Código ${x.codigo}` : ""}{x.etiqueta ? ` · ${x.etiqueta}` : ""}</p>
                  <h1 className="mt-1 text-2xl font-black text-slate-900 sm:text-3xl">{x.titulo}</h1>
                  {(x.bairro || x.cidade) && <p className="mt-1 flex items-center gap-1 text-slate-600"><MapPin className="h-4 w-4" />{[x.condominio, x.bairro, x.cidade, x.uf].filter(Boolean).join(" – ")}</p>}
                  <div className="mt-3"><Atributos x={x} grande /></div>
                </div>
                {x.descricao && <section><h2 className="mb-2 text-lg font-bold">Descrição</h2><p className="whitespace-pre-line leading-relaxed text-slate-700">{x.descricao}</p></section>}
                {x.diferenciais && <section><h2 className="mb-2 text-lg font-bold">Diferenciais</h2><p className="whitespace-pre-line text-slate-700">{Array.isArray(x.diferenciais) ? x.diferenciais.join("\n") : x.diferenciais}</p></section>}
                {x.infraestrutura && <section><h2 className="mb-2 text-lg font-bold">Infraestrutura</h2><p className="whitespace-pre-line text-slate-700">{Array.isArray(x.infraestrutura) ? x.infraestrutura.join("\n") : x.infraestrutura}</p></section>}
                {x.lat && x.lng && <section><h2 className="mb-2 text-lg font-bold">Localização</h2><a href={`https://www.google.com/maps?q=${x.lat},${x.lng}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-3 font-semibold text-[var(--cor)] ring-1 ring-slate-200"><MapPin className="h-4 w-4" />Ver no Google Maps</a></section>}
              </div>
              <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
                <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                  {x.vendido ? <p className="text-2xl font-black text-red-600">Vendido</p> : <>
                    <p className="text-sm text-slate-500">{x.a_partir_de ? "A partir de" : "Valor"}</p>
                    <p className="text-3xl font-black text-slate-900" data-testid="site-item-valor">{brl(x.valor) || "Consulte"}</p>
                    {x.entrada_minima ? <p className="mt-1 text-sm text-slate-600">Entrada a partir de {brl(x.entrada_minima)}{x.parcela_minima ? ` · parcelas a partir de ${brl(x.parcela_minima)}` : ""}</p> : null}
                  </>}
                  <button onClick={compartilhar} className="mt-3 flex items-center gap-1 text-sm font-semibold text-slate-600 hover:text-[var(--cor)]"><Share2 className="h-4 w-4" />Compartilhar</button>
                </div>
                <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200"><h2 className="mb-3 font-bold">{x.vendido ? "Quer algo parecido?" : "Tenho interesse"}</h2><FormContato x={x} /></div>
              </aside>
            </div>
          )}
      </main>
    </Moldura>
  );
}

// Decide, ao abrir em "/", se o endereço é o site de uma imobiliária (domínio cadastrado em Configurações → Site).
export async function eSite() {
  const h = window.location.hostname;
  try { if (B && new URL(B).hostname === h) return false; } catch { /* segue */ }
  if (/^(localhost|127\.|192\.168\.)/.test(h)) return false;
  const k = `site_host:${h}`;
  const c = sessionStorage.getItem(k);
  if (c) return c === "1";
  try {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 3000);
    const r = await fetch(`${B}/api/public/site/dominio?h=${encodeURIComponent(h)}`, { signal: ctl.signal }).then((x) => x.json());
    clearTimeout(t);
    sessionStorage.setItem(k, r.site ? "1" : "0");
    return !!r.site;
  } catch { return false; }
}
