import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { MessageCircle } from "lucide-react";
import { api, errMsg, maskPhone } from "@/lib/api";

const B = process.env.REACT_APP_BACKEND_URL;

// Página pública do link de contato: nome + WhatsApp + LGPD → cria o lead e abre o WhatsApp
export default function PublicContato() {
  const { slug } = useParams();
  const [info, setInfo] = useState(null);
  const [erro, setErro] = useState("");
  const [f, setF] = useState({ nome: "", whatsapp: "", lgpd: false, site: "" });
  const [env, setEnv] = useState(false);
  const [fim, setFim] = useState(null);
  useEffect(() => { api.get(`/public/contato/${slug}`).then((r) => setInfo(r.data)).catch((e) => setErro(errMsg(e))); }, [slug]);
  const enviar = async (e) => {
    e.preventDefault();
    setEnv(true);
    setErro("");
    try {
      const { data } = await api.post(`/public/contato/${slug}`, f);
      setFim(data);
      if (data.whatsapp) window.location.href = data.whatsapp;
    } catch (er) { setErro(errMsg(er)); } finally { setEnv(false); }
  };
  if (erro && !info) return <div className="grid min-h-screen place-items-center p-6 text-center text-sm" data-testid="contato-erro">{erro}</div>;
  if (!info) return null;
  const inp = "h-12 w-full rounded-xl border border-slate-300 px-3 text-base outline-none focus:border-emerald-600";
  return (
    <div className="min-h-screen bg-emerald-50 px-4 py-8" data-testid="contato-page">
      <div className="mx-auto max-w-md overflow-hidden rounded-2xl bg-white shadow">
        {info.tem_imagem && <img src={`${B}/api/public/contato/${slug}/imagem`} alt={info.titulo} className="max-h-64 w-full object-cover" data-testid="contato-imagem" />}
        <div className="space-y-4 p-6">
          <h1 className="text-2xl font-bold text-slate-900" data-testid="contato-titulo">{info.titulo}</h1>
          {fim ? (
            <div className="space-y-3 text-sm" data-testid="contato-ok">
              <p>Obrigado! {fim.destino === "corretor" && fim.corretor ? `Você vai falar com ${fim.corretor}.` : "Você vai falar com a nossa equipe."}</p>
              {fim.whatsapp ? <a href={fim.whatsapp} className="flex h-12 items-center justify-center gap-2 rounded-xl bg-emerald-600 font-bold text-white" data-testid="contato-abrir-whatsapp"><MessageCircle className="h-5 w-5" />Abrir o WhatsApp</a>
                : <p data-testid="contato-sem-whatsapp">Recebemos seu contato. Em instantes um corretor vai chamar você no WhatsApp.</p>}
            </div>
          ) : (
            <form onSubmit={enviar} className="space-y-3">
              <p className="text-sm text-slate-600">Informe seu nome e WhatsApp para falar com um corretor agora.</p>
              <input className={inp} placeholder="Seu nome" autoComplete="name" value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} data-testid="contato-nome" />
              <input className={inp} placeholder="WhatsApp com DDD" inputMode="tel" autoComplete="tel" value={f.whatsapp} onChange={(e) => setF({ ...f, whatsapp: maskPhone(e.target.value) })} data-testid="contato-whatsapp" />
              <input className="hidden" tabIndex={-1} autoComplete="off" value={f.site} onChange={(e) => setF({ ...f, site: e.target.value })} aria-hidden="true" />
              <label className="flex items-start gap-2 text-xs text-slate-600"><input type="checkbox" className="mt-0.5 h-4 w-4" checked={f.lgpd} onChange={(e) => setF({ ...f, lgpd: e.target.checked })} data-testid="contato-lgpd" />
                <span>Autorizo o uso do meu nome e WhatsApp para este atendimento, conforme a <a href="/privacidade" target="_blank" rel="noreferrer" className="underline">Política de Privacidade</a> (LGPD).</span></label>
              {erro && <p className="text-sm text-red-700" data-testid="contato-msg-erro">{erro}</p>}
              <button type="submit" disabled={env || !f.nome.trim() || f.whatsapp.replace(/\D/g, "").length < 10 || !f.lgpd} className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 text-base font-bold text-white transition-opacity disabled:opacity-50" data-testid="contato-enviar">
                <MessageCircle className="h-5 w-5" />{env ? "Abrindo…" : "FALAR NO WHATSAPP"}</button>
            </form>)}
        </div>
      </div>
    </div>);
}
