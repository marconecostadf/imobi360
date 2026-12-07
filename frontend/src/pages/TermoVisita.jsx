import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { CheckCircle2, FileDown, MapPin, MessageCircle } from "lucide-react";
import { api, errMsg, BASE, fmtDateTime, maskPhone, maskCPF, waNum } from "@/lib/api";
import { Logo, MarcaTxt } from "@/components/Marca";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { usePublicMarca } from "@/components/PublicMarca";
import { Pad } from "@/pages/Assinar";


// mesmo texto do servidor (termo_visita._texto), montado com o imóvel conferido na tela
const textoTermo = (d, f) => {
  const e = d.empresa, c = d.corretor;
  const im = f.imovel.trim() + (f.unidade.trim() ? `, ${f.unidade.trim()}` : "");
  return `Declaro, para os devidos fins, que nesta data visitei o imóvel ${im}${f.endereco.trim() ? `, localizado em ${f.endereco.trim()},` : ","} que me foi apresentado pela ${e.nome}${e.creci ? ` (CRECI ${e.creci})` : ""}, por intermédio do(a) corretor(a) ${c.nome}${c.creci ? `, CRECI ${c.creci}` : ""}. `
    + "Declaro também que tomei conhecimento deste imóvel e das suas condições por meio desta imobiliária e que, caso venha a negociá-lo, direta ou indiretamente, inclusive por meio de terceiros, a intermediação será reconhecida como realizada por ela, nos termos dos artigos 722 a 729 do Código Civil. "
    + "Autorizo o registro dos meus dados, desta assinatura, da data, da hora e da localização do aparelho para comprovar a visita (LGPD).";
};

function Linha({ k, v }) {
  return <div className="flex justify-between gap-3 border-b py-2 text-sm last:border-0"><span className="text-muted-foreground">{k}</span><span className="text-right font-medium">{v || "-"}</span></div>;
}

export default function TermoVisita() {
  const { token } = useParams();
  usePublicMarca("Termo de visita");
  const [d, setD] = useState(null);
  const [f, setF] = useState({ cpf: "", imovel: "", unidade: "", endereco: "", acompanhantes: "" });
  const [img, setImg] = useState(null);
  const [aceite, setAceite] = useState(false);
  const [geo, setGeo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [agora, setAgora] = useState(new Date());
  const url = `/public/termo-visita/${token}`;
  const load = () => api.get(url).then((r) => {
    setD(r.data);
    setF({ cpf: maskCPF(r.data.cliente.cpf), imovel: r.data.imovel.nome || "", unidade: r.data.imovel.unidade || "", endereco: r.data.imovel.endereco || "", acompanhantes: r.data.acompanhantes || "" });
  }).catch(() => setD(false));
  useEffect(() => { load(); }, [token]); // eslint-disable-line
  useEffect(() => { const i = setInterval(() => setAgora(new Date()), 20000); return () => clearInterval(i); }, []);
  useEffect(() => {
    // localização do aparelho no momento da assinatura (opcional: o termo vale sem ela)
    if (!d || d.status !== "pendente" || !navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition((p) => setGeo({ lat: p.coords.latitude, lng: p.coords.longitude, precisao: p.coords.accuracy }), () => setGeo(false), { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 });
  }, [d?.status]); // eslint-disable-line
  const s = (k) => (e) => setF({ ...f, [k]: k === "cpf" ? maskCPF(e.target.value) : e.target.value });
  const send = async () => {
    setBusy(true);
    try { await api.post(url, { ...f, imagem: img, aceite, ...(geo || {}) }); } catch (e) { setBusy(false); return toast.error(errMsg(e)); }
    setBusy(false);
    toast.success("Visita confirmada. Termo assinado!");
    load();
  };
  if (d === null) return <div className="grid h-screen place-items-center text-muted-foreground">Carregando…</div>;
  if (d === false) return <div className="grid h-screen place-items-center text-muted-foreground" data-testid="termo-visita-invalido">Link inválido.</div>;
  const pdf = `${BASE}/api${url}/pdf`;
  const assinado = d.status === "assinado";
  const msgCliente = `Olá, ${d.cliente.nome.split(" ")[0]}! Obrigado pela visita ao ${d.imovel.nome}. Segue o seu termo de visita: ${pdf}`;
  return (
    <div className="min-h-screen bg-background px-4 py-6" data-testid="termo-visita-page">
      <div className="mx-auto max-w-xl space-y-4">
        <div className="flex items-center gap-3"><Logo className="h-10 max-w-[140px]" fallback={<span className="font-display text-lg font-bold"><MarcaTxt up={false} /></span>} /><div><p className="text-lg font-bold tracking-wide"><MarcaTxt /></p><p className="text-xs text-muted-foreground">Termo de visita</p></div></div>
        <div className="rounded-2xl border bg-card p-4">
          <h1 className="font-display text-2xl font-bold">Termo de visita</h1>
          <div className="mt-2">
            <Linha k="Cliente" v={d.cliente.nome} />
            <Linha k="Telefone" v={maskPhone(d.cliente.telefone)} />
            <Linha k="Corretor(a)" v={d.corretor.nome + (d.corretor.creci ? ` · CRECI ${d.corretor.creci}` : "")} />
            <Linha k="Imobiliária" v={d.empresa.nome} />
            <Linha k="Data e hora" v={assinado ? fmtDateTime(d.assinado_em) : agora.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })} />
            {assinado && <>
              <Linha k="CPF" v={d.cliente.cpf ? maskCPF(d.cliente.cpf) : "não informado"} />
              <Linha k="Imóvel" v={d.imovel.nome + (d.imovel.unidade ? ` · ${d.imovel.unidade}` : "")} />
              {d.imovel.endereco && <Linha k="Endereço" v={d.imovel.endereco} />}
              {d.acompanhantes && <Linha k="Acompanhantes" v={d.acompanhantes} />}
            </>}
          </div>
        </div>
        {assinado ? (
          <div className="space-y-3 rounded-2xl border bg-card p-4" data-testid="termo-visita-assinado">
            <p className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800"><CheckCircle2 className="h-5 w-5" />Visita confirmada: termo assinado em {fmtDateTime(d.assinado_em)}.</p>
            <Button asChild className="h-11 w-full rounded-full"><a href={pdf} target="_blank" rel="noreferrer" data-testid="termo-visita-pdf"><FileDown className="mr-2 h-4 w-4" />Abrir o termo assinado (PDF)</a></Button>
            {d.cliente.telefone && <Button asChild variant="outline" className="h-11 w-full rounded-full border-[#1fa855] text-[#168a45]"><a href={`https://wa.me/${waNum(d.cliente.telefone)}?text=${encodeURIComponent(msgCliente)}`} target="_blank" rel="noreferrer" data-testid="termo-visita-whats"><MessageCircle className="mr-2 h-4 w-4" />Enviar cópia ao cliente pelo WhatsApp</a></Button>}
          </div>
        ) : (
          <>
            <div className="space-y-3 rounded-2xl border bg-card p-4">
              <p className="text-xs font-semibold uppercase text-muted-foreground">Confira antes de passar o celular ao cliente</p>
              <label className="block text-sm">Imóvel visitado<Input value={f.imovel} onChange={s("imovel")} className="mt-1" data-testid="termo-visita-imovel" /></label>
              <label className="block text-sm">Unidade / quadra e lote (opcional)<Input value={f.unidade} onChange={s("unidade")} className="mt-1" placeholder="Ex.: Quadra 3, Lote 12" data-testid="termo-visita-unidade" /></label>
              <label className="block text-sm">Endereço (opcional)<Input value={f.endereco} onChange={s("endereco")} className="mt-1" data-testid="termo-visita-endereco" /></label>
              <label className="block text-sm">CPF do cliente (opcional)<Input value={f.cpf} onChange={s("cpf")} inputMode="numeric" className="mt-1" placeholder="000.000.000-00" data-testid="termo-visita-cpf" /></label>
              <label className="block text-sm">Acompanhantes (opcional)<Input value={f.acompanhantes} onChange={s("acompanhantes")} className="mt-1" placeholder="Nome de quem veio junto" data-testid="termo-visita-acompanhantes" /></label>
            </div>
            <div className="space-y-4 rounded-2xl border bg-card p-4">
              <h2 className="font-display text-lg font-semibold">Declaração do cliente</h2>
              <p className="text-sm leading-relaxed text-slate-700" data-testid="termo-visita-texto">{textoTermo(d, f)}</p>
              <div>
                <p className="mb-1 text-sm font-semibold">Assinatura de {d.cliente.nome}</p>
                <Pad onChange={setImg} />
              </div>
              <label className="flex items-start gap-2 text-sm"><Checkbox checked={aceite} onCheckedChange={setAceite} data-testid="termo-visita-aceite" />Confirmo que visitei o imóvel e concordo com esta declaração. Data, hora, IP e localização do aparelho serão registrados.</label>
              <p className="flex items-center gap-1 text-xs text-muted-foreground" data-testid="termo-visita-geo"><MapPin className="h-3 w-3" />{geo ? `Localização registrada (precisão de ${Math.round(geo.precisao)} m)` : geo === false ? "Localização não liberada: o termo será assinado sem ela" : "Obtendo a localização do aparelho…"}</p>
              <Button className="h-12 w-full rounded-full text-base" disabled={!img || !aceite || busy || !f.imovel.trim()} onClick={send} data-testid="termo-visita-assinar">{busy ? "Enviando…" : "Confirmar visita e assinar"}</Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
