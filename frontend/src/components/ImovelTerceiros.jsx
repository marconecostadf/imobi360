import { useEffect, useState } from "react";
import { ImprimirBtn } from "@/components/Impressao";
import { useParams, Link } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, brl, fileUrl } from "@/lib/api";
import { Card as Box, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { DestaqueSwitch } from "@/components/SiteAdmin";

const COR = { verde: "bg-emerald-600", amarelo: "bg-amber-500", vermelho: "bg-red-600" };
const hoje = () => new Date().toISOString().slice(0, 10);

const Card = ({ title, testid, children }) => (
  <Box data-testid={testid}><h3 className="mb-3 font-display text-base font-semibold">{title}</h3>{children}</Box>
);

export function Selos({ i }) {
  return (
    <span className="flex flex-wrap gap-1" data-testid={`imovel-selos-${i.id}`}>
      {(i.selos || []).map((s) => <span key={s} className="rounded-full bg-slate-900 px-2 py-0.5 text-[10px] font-bold text-white">{s}</span>)}
    </span>
  );
}

export function Cronometro({ x }) {
  if (!x) return null;
  return (
    <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold text-white ${x.vencida ? "bg-slate-500" : COR[x.cor]}`} data-testid="imovel-excl-cronometro">
      {x.vencida ? "Exclusividade vencida" : `Exclusividade: faltam ${x.faltam} dias`}
    </span>
  );
}

async function anexar(url, file, reload, msg) {
  const fd = new FormData();
  fd.append("file", file);
  try { await api.post(url, fd); toast.success(msg); reload(); } catch (e) { toast.error(errMsg(e)); }
}

function Autorizacao({ i, reload }) {
  const a = i.autorizacao || {};
  const [f, setF] = useState({ preco: a.preco || i.situacao?.valor_venda || "", comissao_pct: a.comissao_pct || 6, condicoes: a.condicoes || "", inicio: a.inicio || hoje(), prazo_dias: a.prazo_dias || 180, matricula: a.matricula || "", exclusividade: !!a.exclusividade, excl_dias: a.excl_dias || 180 });
  const s = (k) => (v) => setF({ ...f, [k]: v });
  const emitir = async () => { try { await api.post(`/imoveis/${i.id}/autorizacao`, { ...f, preco: +f.preco, comissao_pct: +f.comissao_pct, prazo_dias: +f.prazo_dias, excl_dias: +f.excl_dias }); toast.success("Autorização de venda emitida"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const pdf = async () => { try { const r = await api.get(`/imoveis/${i.id}/autorizacao/pdf`, { responseType: "blob" }); window.open(URL.createObjectURL(r.data), "_blank"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card title="Autorização de venda" testid="imovel-autorizacao-card">
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField label="Preço de venda" type="number" value={f.preco} onChange={s("preco")} testid="aut-preco" />
        <TextField label="Comissão (%)" type="number" value={f.comissao_pct} onChange={s("comissao_pct")} testid="aut-comissao" />
        <TextField label="Matrícula" value={f.matricula} onChange={s("matricula")} testid="aut-matricula" />
        <TextField label="Início" type="date" value={f.inicio} onChange={s("inicio")} testid="aut-inicio" />
        <TextField label="Prazo (dias)" type="number" value={f.prazo_dias} onChange={s("prazo_dias")} testid="aut-prazo" />
        <TextField label="Condições" value={f.condicoes} onChange={s("condicoes")} testid="aut-condicoes" />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm font-semibold"><Switch checked={f.exclusividade} onCheckedChange={s("exclusividade")} data-testid="aut-exclusividade" />COM EXCLUSIVIDADE</label>
        {f.exclusividade && <TextField label="Exclusividade (dias)" type="number" value={f.excl_dias} onChange={s("excl_dias")} testid="aut-excl-dias" />}
        <Cronometro x={i.exclusividade} />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button className="rounded-full" onClick={emitir} data-testid="aut-emitir-btn">{a.numero ? "Emitir nova autorização / renovar" : "Emitir autorização"}</Button>
        {a.numero && <Button variant="outline" className="rounded-full" onClick={pdf} data-testid="aut-pdf-btn">PDF da autorização nº {a.numero}</Button>}
        {a.numero && <ImprimirBtn path={`/imoveis/${i.id}/autorizacao/pdf`} testid="aut-imprimir-btn" nomePdf={`Autorizacao-${a.numero}.pdf`} />}
        {a.numero && !a.assinada && <label className="cursor-pointer rounded-full border px-4 py-2 text-sm font-semibold" data-testid="aut-anexar-label">Anexar autorização ASSINADA<input type="file" hidden data-testid="aut-anexar-input" onChange={(e) => e.target.files[0] && anexar(`/imoveis/${i.id}/autorizacao/assinada`, e.target.files[0], reload, "Autorização assinada — imóvel liberado")} /></label>}
        {a.assinada && <span className="rounded-full bg-emerald-600 px-3 py-2 text-xs font-bold text-white" data-testid="aut-assinada-selo">AUTORIZAÇÃO ASSINADA</span>}
      </div>
    </Card>
  );
}

function Parceiro({ i, reload }) {
  const p = i.parceiro || {};
  const [f, setF] = useState({ on: !!p.on, nome: p.nome || "", creci: p.creci || "", telefone: p.telefone || "", email: p.email || "", div_imobiliaria: p.div_imobiliaria ?? 50, div_parceiro: p.div_parceiro ?? 50 });
  const s = (k) => (v) => setF({ ...f, [k]: v });
  const salvar = async () => { try { await api.put(`/imoveis/${i.id}/parceiro`, { ...f, div_imobiliaria: +f.div_imobiliaria, div_parceiro: +f.div_parceiro }); toast.success("Parceiro salvo"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card title="Imóvel de parceiro" testid="imovel-parceiro-card">
      <label className="mb-3 flex items-center gap-2 text-sm font-semibold"><Switch checked={f.on} onCheckedChange={s("on")} data-testid="parc-on" />IMÓVEL DE PARCEIRO</label>
      {f.on && <div className="grid gap-3 sm:grid-cols-3">
        <TextField label="Imobiliária/corretor parceiro" value={f.nome} onChange={s("nome")} testid="parc-nome" />
        <TextField label="CRECI" value={f.creci} onChange={s("creci")} testid="parc-creci" />
        <TextField label="Telefone" value={f.telefone} onChange={s("telefone")} testid="parc-telefone" />
        <TextField label="E-mail" value={f.email} onChange={s("email")} testid="parc-email" />
        <TextField label="% imobiliária" type="number" value={f.div_imobiliaria} onChange={s("div_imobiliaria")} testid="parc-div-imob" />
        <TextField label="% parceiro" type="number" value={f.div_parceiro} onChange={s("div_parceiro")} testid="parc-div-parc" />
      </div>}
      <div className="mt-3 flex flex-wrap gap-2">
        <Button variant="outline" className="rounded-full" onClick={salvar} data-testid="parc-salvar-btn">Salvar parceiro</Button>
        {p.on && !p.confirmada && <label className="cursor-pointer rounded-full border px-4 py-2 text-sm font-semibold">Anexar acordo de parceria<input type="file" hidden data-testid="parc-acordo-input" onChange={(e) => e.target.files[0] && anexar(`/imoveis/${i.id}/parceria/confirmada`, e.target.files[0], reload, "Parceria confirmada — imóvel liberado")} /></label>}
        {p.confirmada && <span className="rounded-full bg-emerald-600 px-3 py-2 text-xs font-bold text-white" data-testid="parc-confirmada-selo">PARCERIA CONFIRMADA</span>}
      </div>
    </Card>
  );
}

function Vitrine({ i, reload }) {
  const [d, setD] = useState(i.descricao_curta || i.descricao_sugerida || "");
  const salvar = async (extra) => { try { await api.put(`/imoveis/${i.id}/vitrine`, { descricao_curta: d, ...extra }); toast.success("Vitrine salva"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const site = async (on) => { try { await api.post(`/imoveis/${i.id}/site`, { on }); toast.success(on ? "Publicado no site" : "Retirado do site"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card title="Vitrine, site e interessados" testid="imovel-vitrine-card">
      <TextField label="Descrição curta" value={d} onChange={setD} testid="vitrine-descricao" />
      <div className="mt-2 flex flex-wrap gap-2">
        {(i.fotos || []).map((f) => <button key={f} onClick={() => salvar({ foto_principal_id: f })} data-testid={`vitrine-foto-${f}`} className={`h-16 w-20 overflow-hidden rounded border-2 ${i.foto_principal_id === f ? "border-primary" : "border-transparent"}`}><img src={fileUrl(f)} alt="" className="h-full w-full object-cover" /></button>)}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button variant="outline" className="rounded-full" onClick={() => salvar({})} data-testid="vitrine-salvar-btn">Salvar descrição</Button>
        <label className="flex items-center gap-2 text-sm font-semibold"><Switch checked={!!i.site?.on} disabled={!i.liberado} onCheckedChange={site} data-testid="site-on" />Publicar no site</label>
        <DestaqueSwitch tipo="imovel" id={i.id} site={i.site} reload={reload} />
        {i.site?.on && i.codigo && <a href={`/site/imovel/${i.codigo}`} target="_blank" rel="noreferrer" className="text-xs font-semibold text-primary underline" data-testid="site-ver">Ver no site</a>}
        {i.site?.status && <span className="text-xs text-muted-foreground" data-testid="site-status">{i.site.on ? "Publicado no site" : "Fora do site"} · {i.site.por}</span>}
      </div>
      <p className="mt-3 text-xs font-semibold uppercase text-muted-foreground">Interessados ({(i.interessados || []).length}) · aberto por {(i.aberto_por || []).length}</p>
      {(i.interessados || []).map((x) => <p key={x.id} className="text-sm" data-testid={`interessado-${x.id}`}>{x.corretor_nome}{x.lead_nome ? ` – cliente ${x.lead_nome}` : ""}{x.obs ? ` – ${x.obs}` : ""}</p>)}
    </Card>
  );
}

export function TerceirosBox({ i, reload }) {
  return (
    <div className="space-y-4" data-testid="imovel-terceiros-box">
      <div className="flex flex-wrap items-center gap-2"><span className="font-mono text-sm font-bold" data-testid="imovel-codigo">{i.codigo}</span><Selos i={i} /><Cronometro x={i.exclusividade} /></div>
      {i.pode_editar && <><Autorizacao i={i} reload={reload} /><Parceiro i={i} reload={reload} /><Vitrine i={i} reload={reload} /></>}
    </div>
  );
}

export function ImovelResumo() {
  const { id } = useParams();
  const [r, setR] = useState(null);
  const [obs, setObs] = useState("");
  useEffect(() => { api.get(`/imoveis/resumo/${id}`).then((x) => setR(x.data)).catch((e) => toast.error(errMsg(e))); }, [id]);
  if (!r) return null;
  const tenho = async () => { try { await api.post(`/imoveis/${id}/tenho-cliente`, { obs }); toast.success("Captador e gerente avisados"); setObs(""); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="mx-auto max-w-md" data-testid="imovel-resumo-page">
      <div className="overflow-hidden rounded-xl border bg-card">
        <div className="h-56 bg-emerald-900">{r.foto_principal_id && <img src={fileUrl(r.foto_principal_id)} alt="" className="h-full w-full object-cover" />}</div>
        <div className="space-y-2 p-4">
          <p className="font-mono text-sm font-bold" data-testid="resumo-codigo">{r.codigo}</p>
          <Selos i={{ id: r.id, selos: r.selos }} />
          <p className="font-semibold" data-testid="resumo-descricao">{r.descricao}</p>
          <p className="text-lg font-bold tabular" data-testid="resumo-valor">{brl(r.valor)}</p>
          <p className="text-xs text-muted-foreground">{r.texto}</p>
          <TextField label="Observação (opcional)" value={obs} onChange={setObs} testid="resumo-obs" />
          <div className="flex gap-2">
            <Button className="rounded-full" onClick={tenho} data-testid="resumo-tenho-cliente-btn">Tenho cliente</Button>
            <Button variant="outline" className="rounded-full" asChild><Link to={`/imoveis?codigo=${encodeURIComponent(r.codigo)}`} data-testid="resumo-buscar-btn">Ver em Imóveis de terceiros</Link></Button>
          </div>
        </div>
      </div>
    </div>
  );
}
