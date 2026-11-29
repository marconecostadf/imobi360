import { useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Camera, Image as ImageIcon, X, Minus, Plus, MapPin, FileDown, Printer, MessageCircle, CloudOff, CloudUpload, CheckCircle2 } from "lucide-react";
import { imprimirBlob, janelaCelular, msgErro } from "@/components/Impressao";
import { explicar } from "@/components/PermissaoExplica";
import { api, errMsg, fileUrl, fmtDateTime, brl } from "@/lib/api";
import { abrirWhats } from "@/lib/whats";
import { PageHead, Card, TextField, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { DecisaoBtns } from "@/components/AvalTickets";
import { DetalharAmbiente, ItensGerais } from "@/components/AvalDetalhes";
import { comFids, comprimir, guardarFoto, lerFoto, lerLocal, novoUid, salvarLocal, sincronizar } from "@/lib/fichaOffline";

export const TIPOS = ["Casa", "Apartamento", "Sobrado", "Lote/Terreno", "Chácara", "Comercial", "Outro"];
export const CONSERV = ["Novo", "Bom", "Regular", "Precisa de reforma"];
export const DOCS = [["quitado", "Quitado"], ["financiado", "Financiado"], ["escriturado", "Escriturado"], ["registrado", "Registrado em matrícula"], ["averbada", "Construção averbada"], ["pendencias", "Com pendências"]];
export const COMODOS = [["sala_tv", "Sala de TV"], ["sala_estar", "Sala de estar"], ["sala_jantar", "Sala de jantar"], ["hall", "Hall"], ["cozinha", "Cozinha"], ["quartos", "Quartos"], ["suite", "Suíte"],
  ["banheiro", "Banheiro social"], ["lavabo", "Lavabo"], ["lavanderia", "Lavanderia"], ["varanda", "Varanda/Área gourmet"], ["escritorio", "Escritório"], ["quintal", "Quintal"],
  ["lazer", "Área de lazer"], ["garagem", "Garagem"], ["segunda_casa", "Segunda casa"]];
export const num = (v) => { if (v === "" || v == null) return null; const s = String(v).replace(/[^\d,.-]/g, ""); const n = Number(s.includes(",") || /^-?\d{1,3}(\.\d{3})+$/.test(s) ? s.replace(/\./g, "").replace(",", ".") : s); return Number.isFinite(n) ? n : null; };
// Pretendido × avaliação: verde até 10%, amarelo 10–20%, vermelho acima de 20%
export function diferenca(p0, a0) {
  const p = num(p0); const a = num(a0);
  if (!p || !a) return null;
  const d = p - a; const pct = (d / a) * 100; const ab = Math.abs(pct);
  return { valor: d, pct, cor: ab <= 10 ? "verde" : ab <= 20 ? "amarelo" : "vermelho", texto: d ? `Pretendido ${Math.round(ab)}% ${d > 0 ? "acima" : "abaixo"} da avaliação` : "Pretendido igual à avaliação" };
}
const COR = { verde: "bg-emerald-100 text-emerald-900 border-emerald-400", amarelo: "bg-amber-100 text-amber-900 border-amber-400", vermelho: "bg-red-100 text-red-900 border-red-400" };
const temConteudo = (l) => (l.fotos || []).length || (l.desc || "").trim();

function Miniatura({ f, onDel, onZoom, testid }) {
  const [src, setSrc] = useState(f.fid ? fileUrl(f.fid) : null);
  useEffect(() => { let u; if (!f.fid) lerFoto(f.uid).then((x) => { if (x?.blob) { u = URL.createObjectURL(x.blob); setSrc(u); } else if (x?.fid) setSrc(fileUrl(x.fid)); }); return () => u && URL.revokeObjectURL(u); }, [f.uid, f.fid]);
  return (
    <span className="relative inline-block" data-testid={testid}>
      <button type="button" onClick={() => onZoom(src)} className="block h-14 w-14 overflow-hidden rounded-lg border bg-secondary">{src && <img src={src} alt="" className="h-full w-full object-cover" />}</button>
      <button type="button" onClick={onDel} className="absolute -right-1.5 -top-1.5 rounded-full bg-red-600 p-0.5 text-white" aria-label="Excluir foto" data-testid={`${testid}-excluir`}><X className="h-3 w-3" /></button>
      {!f.fid && <span className="absolute bottom-0 left-0 rounded-tr bg-amber-500 px-1 text-[8px] font-bold text-white">no aparelho</span>}
    </span>
  );
}

// Câmera (traseira no celular; no computador abre a seleção de arquivo) e galeria — só ícones
function FotoBtns({ onFotos, testid }) {
  const cam = useRef(); const gal = useRef();
  const pegar = async (e) => { const fs = [...(e.target.files || [])]; e.target.value = ""; const out = []; for (const f of fs) { const uid = novoUid(); await guardarFoto(uid, { blob: await comprimir(f) }); out.push({ uid }); } if (out.length) onFotos(out); };
  return (
    <span className="inline-flex gap-1">
      <input ref={cam} type="file" accept="image/*" capture="environment" className="hidden" onChange={pegar} data-testid={`${testid}-camera-input`} />
      <input ref={gal} type="file" accept="image/*" multiple className="hidden" onChange={pegar} data-testid={`${testid}-galeria-input`} />
      <Button type="button" size="icon" variant="outline" onClick={() => cam.current.click()} aria-label="Câmera" data-testid={`${testid}-camera`}><Camera className="h-4 w-4" /></Button>
      <Button type="button" size="icon" variant="outline" onClick={() => gal.current.click()} aria-label="Galeria" data-testid={`${testid}-galeria`}><ImageIcon className="h-4 w-4" /></Button>
    </span>
  );
}

function Fotos({ lista = [], set, zoom, testid }) {
  return (
    <span className="flex flex-wrap items-center gap-2">
      <FotoBtns onFotos={(n) => set([...lista, ...n])} testid={testid} />
      {lista.map((f, i) => <Miniatura key={f.uid} f={f} onZoom={zoom} onDel={() => window.confirm("Excluir esta foto?") && set(lista.filter((_, j) => j !== i))} testid={`${testid}-foto-${i}`} />)}
    </span>
  );
}

function Comodo({ k, label, it = {}, set, zoom }) {
  const linhas = it.linhas || [];
  const marcar = (v) => { if (!v && linhas.some(temConteudo) && !window.confirm(`Desmarcar ${label}? As fotos e descrições deste item serão apagadas.`)) return; set(v ? { on: true, linhas: [{ desc: "", fotos: [] }] } : { on: false, linhas: [] }); };
  const qtd = (n) => { if (n < 1) return; if (n < linhas.length && temConteudo(linhas[linhas.length - 1]) && !window.confirm("A última linha tem foto/descrição. Retirar mesmo assim?")) return; set({ ...it, linhas: n > linhas.length ? [...linhas, ...Array.from({ length: n - linhas.length }, () => ({ desc: "", fotos: [] }))] : linhas.slice(0, n) }); };
  const L = (i, v) => set({ ...it, linhas: linhas.map((l, j) => (j === i ? { ...l, ...v } : l)) });
  return (
    <div className="border-b py-2" data-testid={`ficha-comodo-${k}`}>
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex min-w-[11rem] items-center gap-2 font-medium"><Checkbox checked={!!it.on} onCheckedChange={(v) => marcar(!!v)} data-testid={`ficha-comodo-${k}-check`} />{label}</label>
        {it.on && <span className="flex items-center gap-1"><Button type="button" size="icon" variant="outline" className="h-8 w-8" onClick={() => qtd(linhas.length - 1)} aria-label="Diminuir" data-testid={`ficha-comodo-${k}-menos`}><Minus className="h-3 w-3" /></Button>
          <span className="w-8 text-center font-bold tabular-nums" data-testid={`ficha-comodo-${k}-qtd`}>{linhas.length}</span>
          <Button type="button" size="icon" variant="outline" className="h-8 w-8" onClick={() => qtd(linhas.length + 1)} aria-label="Aumentar" data-testid={`ficha-comodo-${k}-mais`}><Plus className="h-3 w-3" /></Button>
          {k === "garagem" && <span className="text-xs text-muted-foreground">carro(s)/vaga(s)</span>}</span>}
      </div>
      {it.on && linhas.map((l, i) => (
        <div key={i} className="ml-6 mt-2 flex flex-wrap items-center gap-2" data-testid={`ficha-comodo-${k}-linha-${i}`}>
          <span className="w-5 text-xs text-muted-foreground">{i + 1}.</span>
          <Fotos lista={l.fotos} set={(fotos) => L(i, { fotos })} zoom={zoom} testid={`ficha-comodo-${k}-${i}`} />
          <input value={l.desc || ""} onChange={(e) => L(i, { desc: e.target.value })} placeholder={k === "quartos" ? 'Descrição (ex.: "Suíte master")' : "Descrição"} className="h-9 min-w-[12rem] flex-1 rounded-md border px-2 text-sm" data-testid={`ficha-comodo-${k}-${i}-desc`} />
          <DetalharAmbiente k={k} det={l.det} set={(det) => L(i, { det })} testid={`ficha-comodo-${k}-${i}`} />
        </div>))}
    </div>
  );
}

function Sinc({ st }) {
  if (!st) return null;
  const m = { pendente: [CloudOff, "Avaliação salva no aparelho – será enviada quando houver internet", "bg-amber-100 text-amber-900"], enviando: [CloudUpload, "Enviando…", "bg-sky-100 text-sky-900"], enviado: [CheckCircle2, "Enviado", "bg-emerald-100 text-emerald-900"] }[st];
  const [I, t, c] = m;
  return <span className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${c}`} data-testid="ficha-sinc" data-status={st}><I className="h-3.5 w-3.5" />{t}</span>;
}

export default function FichaAvaliacao() {
  const { id } = useParams();
  const nav = useNavigate();
  const [a, setA] = useState(null);
  const [srv, setSrv] = useState(null);
  const [d, setD] = useState(null);
  const [sinc, setSinc] = useState(null);
  const [zoom, setZoom] = useState(null);
  const rev = useRef(0);
  const [reabrindo, setReabrindo] = useState(false);
  const enviar = async () => {
    if (!navigator.onLine) return setSinc("pendente");
    setSinc("enviando");
    try {
      const r = await sincronizar(id);
      if (r) { setSrv(r.ficha); setD((x) => comFids(x, r.dados)); if (r.pendente) setTimeout(enviar, 500); }
      const loc = await lerLocal(id); setSinc(loc?.pendente ? "pendente" : "enviado"); return !loc?.pendente;
    } catch (e) { setSinc("pendente"); if (e?.response) toast.error(errMsg(e)); return false; }
  };
  const timer = useRef(null);
  useEffect(() => {
    (async () => {
      const loc = await lerLocal(id);
      try {
        const [av, fi] = await Promise.all([api.get("/avaliacoes", { params: {} }).then((r) => r.data.find((x) => x.id === id)), api.get(`/avaliacoes/${id}/ficha`).then((r) => r.data)]);
        setA(av || { id, proprietario: {}, corretor_nome: "" }); setSrv(fi);
        const usaLocal = loc && (loc.pendente || (loc.rev || 0) >= (fi.rev || 0));
        setD(usaLocal ? loc.dados : fi.dados || {}); rev.current = Math.max(loc?.rev || 0, fi.rev || 0);
        if (loc?.pendente) enviar();
      } catch (e) {
        if (!loc) { toast.error(e?.response ? errMsg(e) : "Sem internet e sem rascunho desta avaliação no aparelho"); return; }
        setA(loc.avaliacao || { id, proprietario: {} }); setD(loc.dados); rev.current = loc.rev || 0; setSinc(loc.pendente ? "pendente" : null);
      }
    })();
    const on = () => enviar();
    window.addEventListener("online", on);
    return () => window.removeEventListener("online", on);
  }, [id]); // eslint-disable-line
  // Tudo é gravado no aparelho na hora (não se perde ao fechar o app)
  const mudar = (patch) => {
    if (srv?.status === "concluida" && !reabrindo) return toast.info("Avaliação concluída. Clique em REABRIR PARA EDITAR.");
    setD((x) => { const n = { ...x, ...patch }; rev.current = Date.now(); salvarLocal(id, { dados: n, rev: rev.current, pendente: true, avaliacao: a, reabrir: reabrindo }); setSinc("pendente"); return n; });
    clearTimeout(timer.current); timer.current = setTimeout(() => navigator.onLine && enviar(), 3000);  // com internet, envia sozinho
  };
  const [gerando, setGerando] = useState(false);
  if (!d || !a) return <p className="p-6 text-sm text-muted-foreground" data-testid="ficha-carregando">Carregando ficha…</p>;
  const doc = d.doc || {}; const e = d.endereco || {}; const geo = d.geo || {};
  const E = (k) => (v) => mudar({ endereco: { ...e, [k]: v } });
  const cep = async (v) => { E("cep")(v); const n = v.replace(/\D/g, ""); if (n.length === 8) { try { const r = await fetch(`https://viacep.com.br/ws/${n}/json/`).then((x) => x.json()); if (!r.erro) mudar({ endereco: { ...e, cep: v, rua: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf } }); } catch { toast.info("Sem internet: preencha o endereço manualmente"); } } };
  const gps = async () => !(await explicar("local")) ? null : navigator.geolocation ? navigator.geolocation.getCurrentPosition((p) => { const lat = p.coords.latitude.toFixed(6); const lng = p.coords.longitude.toFixed(6); mudar({ geo: { lat, lng, maps: `https://www.google.com/maps?q=${lat},${lng}` } }); toast.success("Localização gravada"); }, (er) => toast.error(er?.code === 1 ? "Localização bloqueada: toque no cadeado ao lado do endereço (ou Configurações do aparelho → Permissões) e permita a localização." : "Não foi possível obter a localização: ligue o GPS do aparelho e tente de novo."), { enableHighAccuracy: true, timeout: 15000 }) : toast.error("GPS indisponível");
  const coord = (v) => { const m = String(v).match(/(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)/); mudar({ geo: m ? { lat: m[1], lng: m[2], maps: `https://www.google.com/maps?q=${m[1]},${m[2]}`, texto: v } : { ...geo, texto: v } }); };
  const dif = diferenca(d.preco_pretendido, d.preco_avaliacao);
  const concluida = srv?.status === "concluida";
  const concluir = async () => {
    if (!(d.fachada || []).length) return toast.error("Para concluir, tire ou escolha a FOTO DA FACHADA");
    if (!d.tipo) return toast.error("Informe o tipo do imóvel");
    if (!d.preco_estudar && !num(d.preco_avaliacao)) return toast.error("Informe o preço de avaliação ou marque Preço a estudar");
    if (!navigator.onLine) return toast.info("Sem internet: a ficha está salva no aparelho. Conclua quando a conexão voltar.");
    try { await enviar(); const { data } = await api.post(`/avaliacoes/${id}/ficha/concluir`, { dados: (await lerLocal(id))?.dados || d, rev: rev.current }); setSrv(data); setReabrindo(false); const l = await lerLocal(id); if (l) await salvarLocal(id, { ...l, reabrir: false }); toast.success("Avaliação concluída"); } catch (er) { toast.error(errMsg(er)); }
  };
  const pdf = async (modo) => {
    if (gerando) return;
    setGerando(true);
    const w = modo === "ver" ? window.open("", "_blank") : modo === "imprimir" ? janelaCelular() : null;
    try {
      await enviar();
      const r = await api.get(`/avaliacoes/${id}/ficha/pdf`, { responseType: "blob" });
      const u = URL.createObjectURL(r.data);
      if (modo === "baixar") { const l = document.createElement("a"); l.href = u; l.download = `avaliacao-${id.slice(0, 8)}.pdf`; l.click(); }
      else if (modo === "imprimir") imprimirBlob(r.data, w); // mesmo caminho de impressão do orçamento
      else if (w) w.location.href = u;
    } catch (er) { w?.close(); toast.error(await msgErro(er)); } finally { setGerando(false); }
  };
  const whats = async () => {
    try { await enviar(); const { data } = await api.post(`/avaliacoes/${id}/ficha/pdf-link`); abrirWhats(`https://wa.me/?text=${encodeURIComponent(`Ficha de avaliação do imóvel – ${a.proprietario?.nome || ""}: ${data.url}`)}`); } catch (er) { toast.error(errMsg(er)); }
  };
  return (
    <div data-testid="ficha-avaliacao-page" className="pb-24">
      <PageHead title="Ficha de avaliação" sub={`${a.proprietario?.nome || ""} · corretor ${a.corretor_nome || ""}${concluida ? ` · concluída por ${srv.avaliado_por} em ${fmtDateTime(srv.avaliado_em)}` : " · rascunho"}`}>
        <Sinc st={sinc} /><Button variant="outline" onClick={() => nav("/avaliacoes")} data-testid="ficha-voltar">Voltar</Button>
      </PageHead>
      <Card className="mb-4 space-y-3 p-4">
        <p className="font-display font-semibold">Dados gerais</p>
        <div className="grid gap-2 sm:grid-cols-3">
          <NativeSelect label="Tipo do imóvel" value={d.tipo || ""} onChange={(v) => mudar({ tipo: v })} options={TIPOS.map((t) => ({ value: t, label: t }))} placeholder="Selecione" testid="ficha-tipo" />
          <NativeSelect label="Estado de conservação" value={d.conservacao || ""} onChange={(v) => mudar({ conservacao: v })} options={CONSERV.map((t) => ({ value: t, label: t }))} placeholder="Selecione" testid="ficha-conservacao" />
          <TextField label="Idade aproximada (anos)" value={d.idade || ""} onChange={(v) => mudar({ idade: v.replace(/\D/g, "") })} testid="ficha-idade" />
        </div>
        <p className="text-sm font-semibold">Documentação</p>
        <div className="flex flex-wrap gap-x-5 gap-y-2">{DOCS.map(([k, l]) => <label key={k} className="flex items-center gap-2 text-sm"><Checkbox checked={!!doc[k]} onCheckedChange={(v) => mudar({ doc: { ...doc, [k]: !!v } })} data-testid={`ficha-doc-${k}`} />{l}</label>)}</div>
        <div className="grid gap-2 sm:grid-cols-2">
          {doc.financiado && <TextField label="Saldo devedor aproximado (R$)" value={doc.saldo || ""} onChange={(v) => mudar({ doc: { ...doc, saldo: v } })} testid="ficha-doc-saldo" />}
          {doc.pendencias && <TextField label="Descreva as pendências" value={doc.pendencias_txt || ""} onChange={(v) => mudar({ doc: { ...doc, pendencias_txt: v } })} testid="ficha-doc-pendencias-txt" />}
        </div>
        <div className="flex flex-wrap items-center gap-3 rounded-lg border-2 border-dashed p-3" data-testid="ficha-fachada"><b className="text-sm">FOTO DA FACHADA <span className="text-red-600">*</span></b><Fotos lista={d.fachada} set={(v) => mudar({ fachada: v })} zoom={setZoom} testid="ficha-fachada" /></div>
      </Card>
      <Card className="mb-4 p-4"><p className="mb-1 font-display font-semibold">Cômodos e itens</p>
        {COMODOS.map(([k, l]) => <Comodo key={k} k={k} label={l} it={(d.comodos || {})[k]} zoom={setZoom} set={(v) => mudar({ comodos: { ...(d.comodos || {}), [k]: v } })} />)}</Card>
      <Card className="mb-4 p-4"><p className="mb-2 font-display font-semibold">Itens gerais do imóvel</p><ItensGerais d={d} mudar={mudar} Fotos={Fotos} zoom={setZoom} /></Card>
      <Card className="mb-4 space-y-3 p-4">
        <p className="font-display font-semibold">Imóvel</p>
        <div className="grid gap-2 sm:grid-cols-2"><TextField label="Área construída (m²)" value={d.area_construida || ""} onChange={(v) => mudar({ area_construida: v })} testid="ficha-area-construida" /><TextField label="Área total (m²)" value={d.area_total || ""} onChange={(v) => mudar({ area_total: v })} testid="ficha-area-total" /></div>
        <div className="grid gap-2 sm:grid-cols-4">
          <TextField label="CEP" value={e.cep || ""} onChange={cep} testid="ficha-cep" /><TextField label="Rua" value={e.rua || ""} onChange={E("rua")} testid="ficha-rua" /><TextField label="Número" value={e.numero || ""} onChange={E("numero")} testid="ficha-numero" /><TextField label="Complemento" value={e.complemento || ""} onChange={E("complemento")} testid="ficha-complemento" />
          <TextField label="Bairro" value={e.bairro || ""} onChange={E("bairro")} testid="ficha-bairro" /><TextField label="Cidade" value={e.cidade || ""} onChange={E("cidade")} testid="ficha-cidade" /><TextField label="UF" value={e.uf || ""} onChange={E("uf")} testid="ficha-uf" />
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <Button type="button" variant="outline" onClick={gps} data-testid="ficha-gps"><MapPin className="mr-1 h-4 w-4" />Usar minha localização</Button>
          <TextField label="Ou cole as coordenadas/link do ponto marcado no mapa" value={geo.texto || (geo.lat ? `${geo.lat}, ${geo.lng}` : "")} onChange={coord} testid="ficha-coordenadas" />
          <a href={geo.maps || `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent([e.rua, e.numero, e.bairro, e.cidade, e.uf].filter(Boolean).join(", "))}`} target="_blank" rel="noreferrer" className="pb-2 text-sm text-primary underline" data-testid="ficha-mapa-link">{geo.maps ? "Ver no Google Maps" : "Abrir o mapa para marcar"}</a>
        </div>
        <div className="grid gap-2 sm:grid-cols-3">
          <TextField label="Preço pretendido (R$)" value={d.preco_pretendido || ""} onChange={(v) => mudar({ preco_pretendido: v })} testid="ficha-preco-pretendido" />
          <TextField label={`Preço de avaliação (R$)${d.preco_estudar ? " – opcional" : ""}`} value={d.preco_avaliacao || ""} onChange={(v) => mudar({ preco_avaliacao: v })} testid="ficha-preco-avaliacao" />
          <label className="flex items-center gap-2 pb-2 text-sm font-semibold"><Checkbox checked={!!d.preco_estudar} onCheckedChange={(v) => mudar({ preco_estudar: !!v })} data-testid="ficha-preco-estudar" />PREÇO A ESTUDAR</label>
        </div>
        {dif && <p className={`rounded-xl border-2 p-3 text-base font-bold ${COR[dif.cor]}`} data-testid="ficha-diferenca" data-cor={dif.cor}>Diferença: {brl(dif.valor)} ({dif.pct > 0 ? "+" : ""}{dif.pct.toFixed(1).replace(".", ",")}%) – {dif.texto}</p>}
        <div><p className="mb-1 text-xs font-semibold uppercase text-muted-foreground">Observações</p><Textarea rows={5} value={d.obs || ""} onChange={(x) => mudar({ obs: x.target.value })} data-testid="ficha-obs" /></div>
      </Card>
      <div className="sticky bottom-0 z-10 flex flex-wrap gap-2 border-t bg-background/95 py-3 backdrop-blur">
        {(!concluida || reabrindo) && <Button variant="outline" onClick={async () => { const ok = await enviar(); if (ok) toast.success("Rascunho salvo"); else if (!navigator.onLine) toast.info("Avaliação salva no aparelho – será enviada quando houver internet"); }} data-testid="ficha-rascunho">SALVAR RASCUNHO</Button>}
        {(!concluida || reabrindo) && <Button onClick={concluir} data-testid="ficha-concluir">CONCLUIR AVALIAÇÃO</Button>}
        {concluida && !reabrindo && <Button variant="outline" onClick={() => setReabrindo(true)} data-testid="ficha-reabrir">REABRIR PARA EDITAR</Button>}
        {concluida && !reabrindo && !a.descarte && !a.captacao_aprovada && <DecisaoBtns aid={id} onDone={(m) => nav(`/avaliacoes?aba=${m === "descartar" ? "descartadas" : "aprovadas"}`)} />}
        <Button variant="outline" disabled={gerando} onClick={() => pdf("ver")} data-testid="ficha-pdf"><FileDown className="mr-1 h-4 w-4" />{gerando ? "GERANDO PDF…" : "GERAR PDF DA AVALIAÇÃO"}</Button>
        <Button variant="outline" size="icon" onClick={() => pdf("baixar")} aria-label="Baixar PDF" data-testid="ficha-pdf-baixar"><FileDown className="h-4 w-4" /></Button>
        <Button variant="outline" size="icon" onClick={() => pdf("imprimir")} aria-label="Imprimir PDF" data-testid="ficha-pdf-imprimir"><Printer className="h-4 w-4" /></Button>
        <Button variant="outline" onClick={whats} className="text-emerald-700" data-testid="ficha-pdf-whatsapp"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</Button>
      </div>
      <Dialog open={!!zoom} onOpenChange={(v) => !v && setZoom(null)}><DialogContent className="max-w-3xl" data-testid="ficha-foto-zoom">{zoom && <img src={zoom} alt="" className="max-h-[80vh] w-full object-contain" />}</DialogContent></Dialog>
    </div>
  );
}
