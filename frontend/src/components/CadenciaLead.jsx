// Cadência de 14 dias no lead: roteiro do dia (ligar → WhatsApp 2h depois), "O cliente respondeu" com resposta sugerida e ação,
// Mapa da conversa (etapas com portões e temperatura), nível da resposta e botão Objeção.
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Phone, MessageCircle, Video, Lightbulb, Clock, Snowflake, ShieldQuestion, ChevronRight, ArrowLeft, Check, Copy, Route, Laptop } from "lucide-react";
import { api, errMsg, montarDataHora, waNum } from "@/lib/api";
import { ehCelular } from "@/lib/whats";
import { avisarContato } from "@/lib/contatoLead";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const hojeISO = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
const somaDias = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
const hora = (s) => (s ? new Date(s).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" }) : "");
const dataBR = (s) => (s ? s.slice(0, 10).split("-").reverse().join("/") : "");
export const waLink = (tel, txt) => `https://wa.me/${tel}${txt ? `?text=${encodeURIComponent(txt)}` : ""}`;

// trechos entre colchetes que o corretor precisa completar ficam destacados
export function Roteiro({ texto, className = "" }) {
  const partes = (texto || "").split(/(\[[^\]]+\])/g);
  return (
    <p className={`whitespace-pre-line rounded-lg bg-secondary/60 p-3 text-[15px] leading-relaxed ${className}`}>
      {partes.map((p, i) => (p.startsWith("[") && p.endsWith("]") ? <mark key={i} className="rounded bg-amber-100 px-1 font-semibold text-amber-800" title="Complete antes de enviar">{p.slice(1, -1)}</mark> : <span key={i}>{p}</span>))}
    </p>
  );
}

const Dica = ({ children }) => (children ? <p className="mt-2 flex gap-2 rounded-lg bg-amber-50 p-2 text-sm text-amber-900"><Lightbulb className="mt-0.5 h-4 w-4 shrink-0" />{children}</p> : null);

export function ComoLigarPC({ children }) {
  const [open, setOpen] = useState(false);
  if (ehCelular()) return null;
  return (
    <>
      <button type="button" className="inline-flex items-center gap-1 text-xs font-medium text-primary underline-offset-2 hover:underline" onClick={() => setOpen(true)} data-testid="cad-como-ligar-pc">
        <Laptop className="h-3.5 w-3.5" />{children || "Ligar pelo computador"}
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader><DialogTitle>Ligar pelo computador</DialogTitle></DialogHeader>
          <p className="text-sm text-muted-foreground">O botão Ligar usa o seu celular. Conecte uma vez por Bluetooth e as ligações saem pelo computador, com o áudio no fone ou na caixa de som do PC.</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-lg border p-3 text-sm"><p className="font-semibold">Windows</p><ol className="mt-1 list-decimal space-y-1 pl-4"><li>Abra o app "Vincular ao Celular" (Phone Link).</li><li>Pareie o celular Android ou iPhone e permita o Bluetooth.</li><li>Na aba Chamadas, libere as ligações.</li><li>Ao tocar em Ligar, escolha "Vincular ao Celular" como app padrão.</li></ol></div>
            <div className="rounded-lg border p-3 text-sm"><p className="font-semibold">Mac</p><ol className="mt-1 list-decimal space-y-1 pl-4"><li>iPhone e Mac na mesma conta Apple, com Wi‑Fi e Bluetooth ligados.</li><li>No iPhone: Ajustes › Celular › Chamadas em Outros Dispositivos › ative o Mac.</li><li>O FaceTime do Mac faz a ligação pelo iPhone.</li></ol></div>
          </div>
          <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900">O celular precisa estar perto do computador e com o Bluetooth ligado. O WhatsApp abre no computador (app ou WhatsApp Web) e não precisa de Bluetooth.</p>
        </DialogContent>
      </Dialog>
    </>
  );
}

// ---------- "O cliente respondeu" ----------
export function RespostaDialog({ open, onClose, lid, nome, tel, respostas, emCadencia, onDone, inicial = null, salvar, soTexto }) {
  const [sel, setSel] = useState(inicial);
  const [d, setD] = useState("");
  const [t, setT] = useState("09:00");
  const [obs, setObs] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) { setSel(inicial); setD(""); setT("09:00"); setObs(""); } }, [open, inicial]);
  const r = respostas.find((x) => x.chave === sel);
  const precisaData = r && !soTexto && ["agendar", "visita", "congelar"].includes(r.acao);
  const confirmar = async (enviar) => {
    if (precisaData && !d) return toast.error(r.acao === "congelar" ? "Escolha a data da reativação" : "Escolha a data e o horário");
    if (enviar) window.open(waLink(tel, r.resposta), "_blank");
    setBusy(true);
    const body = { acao: "respondeu", resposta: r.chave, quando: !precisaData ? null : r.acao === "congelar" ? d : montarDataHora(d, t), texto: obs };
    try {
      if (salvar) { if (await salvar(body)) onClose(); return; } // alteração de um registro já feito
      await api.post(`/crm/leads/${lid}/cadencia`, body);
      toast.success(r.acao_nome);
      onClose(); onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const doDia = respostas.filter((x) => x.do_dia), outras = respostas.filter((x) => !x.do_dia);
  const Opc = ({ x }) => (
    <button type="button" onClick={() => setSel(x.chave)} className="flex w-full items-center justify-between rounded-xl border bg-card px-4 py-3 text-left text-[15px] font-medium hover:bg-secondary" data-testid={`cad-resp-${x.chave}`}>
      “{x.cliente}”<ChevronRight className="h-4 w-4 text-muted-foreground" />
    </button>
  );
  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-h-[92vh] max-w-xl overflow-y-auto" data-testid="cad-resposta-dialog">
        {!r ? (
          <>
            <DialogHeader><DialogTitle>O que {nome} respondeu?</DialogTitle></DialogHeader>
            <p className="-mt-2 text-sm text-muted-foreground">{emCadencia ? "Respondeu qualquer coisa, sai da cadência. " : ""}Escolha a resposta mais parecida.</p>
            {doDia.length > 0 && <><p className="text-xs font-bold uppercase text-muted-foreground">Mais comuns hoje</p><div className="grid gap-2">{doDia.map((x) => <Opc key={x.chave} x={x} />)}</div></>}
            <p className="text-xs font-bold uppercase text-muted-foreground">{doDia.length ? "Outras respostas" : "Respostas"}</p>
            <div className="grid gap-2 sm:grid-cols-2">{outras.map((x) => <Opc key={x.chave} x={x} />)}</div>
          </>
        ) : (
          <>
            <button type="button" className="flex w-fit items-center gap-1 text-sm text-muted-foreground" onClick={() => setSel(null)}><ArrowLeft className="h-4 w-4" />Voltar</button>
            <p className="text-xs font-bold uppercase text-muted-foreground">{nome} disse</p>
            <h3 className="-mt-2 font-display text-xl font-semibold">“{r.cliente}”</h3>
            <p className="text-xs font-bold uppercase text-muted-foreground">Responda assim</p>
            <Roteiro texto={r.resposta} className="-mt-2 bg-[#dcf8c6]" />
            <Dica>{r.orientacao}</Dica>
            {precisaData && (
              <div className="space-y-2">
                <p className="text-xs font-bold uppercase text-muted-foreground">{r.acao === "congelar" ? "Reativar quando?" : r.acao === "visita" ? "Visita quando?" : "Retorno quando?"}</p>
                <div className="flex flex-wrap gap-2">
                  {r.acao === "congelar"
                    ? [[30, "30 dias"], [60, "60 dias"], [90, "90 dias"]].map(([n, l]) => <Button key={n} type="button" size="sm" variant={d === somaDias(n) ? "default" : "outline"} className="rounded-full" onClick={() => setD(somaDias(n))}>{l}</Button>)
                    : [["hoje", hojeISO(), "17:00", "Hoje 17h"], ["amanha", somaDias(1), "09:00", "Amanhã 9h"]].map(([k, dd, tt, l]) => <Button key={k} type="button" size="sm" variant={d === dd && t === tt ? "default" : "outline"} className="rounded-full" onClick={() => { setD(dd); setT(tt); }}>{l}</Button>)}
                  <Input type="date" className="w-40" value={d} min={r.acao === "congelar" ? somaDias(1) : hojeISO()} onChange={(e) => setD(e.target.value)} data-testid="cad-resp-data" />
                  {r.acao !== "congelar" && <Input type="time" className="w-28" value={t} onChange={(e) => setT(e.target.value)} data-testid="cad-resp-hora" />}
                </div>
              </div>
            )}
            {["perdido", "comprou"].includes(r.acao) && <Input placeholder="Detalhe (opcional)" value={obs} onChange={(e) => setObs(e.target.value)} />}
            <p className="text-sm text-muted-foreground">Ao confirmar: <b className="text-foreground">{soTexto ? "corrige só o registro" : r.acao_nome}</b>.</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {!salvar && <Button className="h-12 bg-[#1fa855] text-base hover:bg-[#168a45]" disabled={busy} onClick={() => confirmar(true)} data-testid="cad-resp-enviar"><MessageCircle className="mr-2 h-5 w-5" />Enviar e confirmar</Button>}
              <Button variant="outline" className="h-12 text-base" disabled={busy} onClick={() => confirmar(false)} data-testid="cad-resp-confirmar">{salvar ? "Salvar alteração" : "Só confirmar"}</Button>
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ---------- Objeções ----------
export function ObjecaoBtn({ lid, tel, size = "sm", onDone }) {
  const [open, setOpen] = useState(false);
  const [dados, setDados] = useState(null);
  const [o, setO] = useState(null);
  const abrir = async () => { setOpen(true); setO(null); try { setDados((await api.get(`/crm/leads/${lid}/objecoes`)).data); } catch (e) { toast.error(errMsg(e)); } };
  const usar = async (li, enviar) => {
    const le = dados.objecoes[o].leituras[li];
    if (enviar) { avisarContato(lid, "whatsapp"); window.open(waLink(tel, le.script), "_blank"); }
    try { const r = (await api.post(`/crm/leads/${lid}/objecao`, { objecao: o, leitura: li })).data; toast.success(`Objeção registrada${r.acao_nome ? ` · próximo passo: ${r.acao_nome}` : ""}`); setOpen(false); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  const ob = dados && o !== null ? dados.objecoes[o] : null;
  return (
    <>
      <Button size={size} variant="outline" onClick={abrir} data-testid="cad-objecao-btn"><ShieldQuestion className="mr-1 h-4 w-4" />Objeção</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[92vh] max-w-xl overflow-y-auto" data-testid="cad-objecao-dialog">
          {!ob ? (
            <>
              <DialogHeader><DialogTitle>Qual objeção o cliente falou?</DialogTitle></DialogHeader>
              <p className="-mt-2 text-sm text-muted-foreground">Acolher, clarificar, expandir e fechar com um pequeno compromisso.</p>
              {!dados ? <p className="text-sm text-muted-foreground">Carregando…</p> : (
                <div className="grid gap-2 sm:grid-cols-2">{dados.objecoes.map((x, i) => (
                  <button key={i} type="button" onClick={() => setO(i)} className="flex items-center justify-between rounded-xl border bg-card px-4 py-3 text-left text-[15px] font-medium hover:bg-secondary" data-testid={`cad-objecao-${i}`}>“{x.nome}”<ChevronRight className="h-4 w-4 text-muted-foreground" /></button>
                ))}</div>
              )}
            </>
          ) : (
            <>
              <button type="button" className="flex w-fit items-center gap-1 text-sm text-muted-foreground" onClick={() => setO(null)}><ArrowLeft className="h-4 w-4" />Voltar</button>
              <h3 className="font-display text-xl font-semibold">“{ob.nome}”</h3>
              <p className="-mt-2 text-sm text-muted-foreground">Qual é o motivo real por trás da frase? Use o script e feche com o compromisso.</p>
              <div className="space-y-2">{ob.leituras.map((le, i) => (
                <div key={i} className="rounded-xl border p-3">
                  <p className="text-xs font-bold uppercase text-primary">{le.motivo}</p>
                  <Roteiro texto={le.script} className="mt-1 bg-transparent p-0" />
                  <p className="mt-1 text-sm font-semibold text-amber-700">Compromisso: {le.micro}</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => usar(i, true)} data-testid={`cad-objecao-usar-${i}`}><MessageCircle className="mr-1 h-4 w-4" />Enviar e registrar</Button>
                    <Button size="sm" variant="outline" onClick={() => usar(i, false)}>Usei na conversa</Button>
                  </div>
                </div>
              ))}</div>
              {ob.risco && <p className="rounded-lg bg-red-50 p-2 text-sm text-red-800"><b>Se não fizer nada:</b> {ob.risco}</p>}
            </>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}

// ---------- Mapa da conversa ----------
function ConversaTrilha({ lid, conversa, onChange }) {
  const [aberta, setAberta] = useState(null);
  const [c, setC] = useState(conversa);
  useEffect(() => setC(conversa), [conversa]);
  const salvar = async (body) => { try { const r = (await api.post(`/crm/leads/${lid}/conversa`, body)).data; setC(r.conversa); onChange?.(); } catch (e) { toast.error(errMsg(e)); } };
  const ver = aberta ?? c.etapa;
  const e = c.etapas[ver - 1];
  return (
    <div className="rounded-xl border p-3" data-testid="cad-conversa">
      <p className="flex items-center gap-1 text-xs font-bold uppercase text-muted-foreground"><Route className="h-3.5 w-3.5" />Mapa da conversa · etapa {c.etapa} de {c.etapas.length}</p>
      <div className="mt-2 grid grid-cols-6 gap-1">
        {c.etapas.map((x, i) => (
          <button key={i} type="button" onClick={() => setAberta(i + 1)} title={x.titulo}
            className={`rounded-md px-1 py-1.5 text-[11px] font-semibold leading-tight ${i + 1 < c.etapa ? "bg-primary/20 text-primary" : i + 1 === c.etapa ? "bg-primary text-primary-foreground" : "bg-secondary text-muted-foreground"} ${ver === i + 1 ? "ring-2 ring-amber-400" : ""}`}>{x.titulo}</button>
        ))}
      </div>
      {e && (
        <div className="mt-3 space-y-2">
          <p className="text-sm"><b>{e.titulo}:</b> {e.objetivo}</p>
          <Roteiro texto={e.script} />
          {e.erro && <p className="text-xs text-red-700"><b>Erro que trava:</b> {e.erro}</p>}
          {e.portoes.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {e.portoes.filter(([k]) => k !== "temperatura").map(([k, n]) => (
                <button key={k} type="button" onClick={() => salvar({ portao: k, valor: !c.portoes[k] })} className={`flex min-h-10 items-center gap-2 rounded-lg border px-3 text-sm ${c.portoes[k] ? "border-primary bg-primary/10" : ""}`} data-testid={`cad-portao-${k}`}>
                  <span className={`grid h-5 w-5 place-items-center rounded border ${c.portoes[k] ? "border-primary bg-primary text-primary-foreground" : ""}`}>{c.portoes[k] && <Check className="h-3.5 w-3.5" />}</span>{n}
                </button>
              ))}
              {e.portoes.some(([k]) => k === "temperatura") && Object.entries(c.temperaturas).map(([k, n]) => (
                <button key={k} type="button" onClick={() => salvar({ temperatura: k })} className={`min-h-10 rounded-lg border px-3 text-sm ${c.temperatura === k ? "border-primary bg-primary text-primary-foreground" : ""}`} data-testid={`cad-temp-${k}`}>{n}</button>
              ))}
            </div>
          )}
          {ver === 3 && c.temperatura && <p className="text-xs text-muted-foreground">Temperatura: <b>{c.temperaturas[c.temperatura]}</b></p>}
        </div>
      )}
    </div>
  );
}

// ---------- cartão principal ----------
export default function CadenciaLead({ ld, onChange }) {
  const [s, setS] = useState(null);
  const [chamando, setChamando] = useState(false);
  const [resp, setResp] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get(`/crm/leads/${ld.id}/cadencia`).then((r) => { setS(r.data); setMsg(null); }).catch(() => setS(false));
  useEffect(() => { setS(null); setChamando(false); load(); }, [ld.id]); // eslint-disable-line
  if (!s) return null;
  const nome = (ld.nome || "").split(" ")[0];
  const fim = ["perdido", "convertido"].includes(ld.status) || ld.encerrado;
  const cad = s.cadencia;
  const ativa = cad && cad.ativo && ["cad", "reat"].includes(cad.status);
  const recarregar = () => { load(); onChange?.(); };
  const acao = async (body, ok) => {
    setBusy(true);
    try { const r = (await api.post(`/crm/leads/${ld.id}/cadencia`, body)).data; if (ok) toast.success(typeof ok === "function" ? ok(r) : ok); recarregar(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const d = s.dia;
  const tel = waNum(ld.telefone || "");
  const video = d?.canal === "ligar_video";
  const seg = Array.from({ length: 14 }, (_, i) => i + 1);
  return (
    <section className="space-y-3 rounded-xl border-2 border-primary/30 bg-card p-4" data-testid="cad-lead">
      {ativa && d && (
        <>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-xs font-bold uppercase text-primary">{cad.status === "reat" ? d.rotulo : `Cadência · Dia ${cad.dia} de 14`}{d.atrasado && <span className="ml-2 rounded-full bg-red-100 px-2 py-0.5 text-red-700">atrasado</span>}</p>
              <h4 className="font-display text-xl font-semibold">{d.titulo}</h4>
            </div>
            <span className="rounded-full bg-secondary px-2 py-1 text-xs font-semibold">Nível {s.nivel} · {s.niveis[s.nivel]}</span>
          </div>
          {cad.status === "cad" && <div className="grid grid-cols-14 gap-0.5" style={{ gridTemplateColumns: "repeat(14,minmax(0,1fr))" }}>{seg.map((i) => <span key={i} className={`h-1.5 rounded ${i < cad.dia ? "bg-primary/50" : i === cad.dia ? "bg-amber-400" : "bg-secondary"}`} />)}</div>}
          {d.porque && <p className="text-sm text-muted-foreground"><b>Por que funciona:</b> {d.porque}</p>}
          {cad.etapa === "ligar" && (
            <div className="rounded-xl border p-3">
              <p className="text-xs font-bold uppercase text-muted-foreground">Passo 1 · o que falar na ligação</p>
              <Roteiro texto={d.ligacao} className="mt-1" />
              <Dica>{d.dica}</Dica>
              {!chamando ? (
                <div className="mt-3 space-y-1">
                  <Button asChild className="h-12 w-full text-base" data-testid="cad-ligar"><a href={`tel:+${tel}`} onClick={() => { setChamando(true); avisarContato(ld.id, "ligacao", onChange); }}><Phone className="mr-2 h-5 w-5" />Ligar para {nome}</a></Button>
                  <div className="flex justify-center"><ComoLigarPC /></div>
                </div>
              ) : (
                <div className="mt-3 space-y-2">
                  <p className="text-sm font-semibold">Ao desligar, como foi a ligação?</p>
                  <div className="grid gap-2 sm:grid-cols-3">
                    <Button disabled={busy} onClick={async () => { await acao({ acao: "ligou", resultado: "atendeu" }); setChamando(false); setResp({ inicial: null }); }} data-testid="cad-atendeu">Atendeu</Button>
                    <Button variant="outline" disabled={busy} onClick={() => { setChamando(false); acao({ acao: "ligou", resultado: "nao_atendeu" }, (r) => `WhatsApp liberado às ${hora(r.wpp_libera)}`); }} data-testid="cad-nao-atendeu">Não atendeu</Button>
                    <Button variant="outline" disabled={busy} onClick={async () => { await acao({ acao: "ligou", resultado: "atendeu" }); setChamando(false); setResp({ inicial: "r_liga" }); }}>Pediu para ligar depois</Button>
                  </div>
                </div>
              )}
            </div>
          )}
          {cad.etapa === "wpp_espera" && (
            <div className="rounded-xl border p-3">
              <p className="text-xs font-bold uppercase text-muted-foreground">Passo 2 · {video ? "vídeo no WhatsApp" : "WhatsApp"}</p>
              <p className="mt-1 flex items-center gap-1 font-semibold"><Clock className="h-4 w-4" />Liberado às {hora(cad.wpp_libera)}</p>
              <p className="text-sm text-muted-foreground">O sistema avisa você no celular {s.horas_whats}h depois da ligação. O lead sai da programação e volta nessa hora.</p>
              <Roteiro texto={d.whatsapp} className="mt-2 bg-[#dcf8c6]" />
            </div>
          )}
          {cad.etapa === "wpp" && (
            <div className="rounded-xl border p-3">
              <p className="text-xs font-bold uppercase text-muted-foreground">Passo 2 · {video ? "grave um vídeo curto e mande com a mensagem" : "mensagem pronta"}</p>
              <Textarea className="mt-1 min-h-[120px] bg-[#dcf8c6]/60 text-[15px]" value={msg ?? d.whatsapp} onChange={(e) => setMsg(e.target.value)} data-testid="cad-msg" />
              <Dica>{d.dica}</Dica>
              <div className="mt-2 grid gap-2 sm:grid-cols-[1fr_auto]">
                <Button className="h-12 bg-[#1fa855] text-base hover:bg-[#168a45]" disabled={busy} onClick={() => { window.open(waLink(tel, msg ?? d.whatsapp), "_blank"); acao({ acao: "wpp" }, "WhatsApp registrado"); }} data-testid="cad-enviar-wpp">
                  {video ? <Video className="mr-2 h-5 w-5" /> : <MessageCircle className="mr-2 h-5 w-5" />}Enviar no WhatsApp
                </Button>
                <Button variant="outline" className="h-12" onClick={() => { navigator.clipboard?.writeText(msg ?? d.whatsapp).then(() => toast.success("Mensagem copiada")); }}><Copy className="mr-1 h-4 w-4" />Copiar</Button>
              </div>
            </div>
          )}
          {cad.etapa === "aguardando" && (
            <div className="rounded-xl border bg-secondary/40 p-3">
              <p className="font-semibold">Tentativas de hoje feitas. Agora é esperar.</p>
              <p className="text-sm text-muted-foreground">Se {nome} responder, toque em "Respondeu". Se não, o lead passa para o próximo dia sozinho.</p>
            </div>
          )}
          <div className="grid gap-2 sm:grid-cols-2">
            <Button className="h-12 text-base" onClick={() => setResp({ inicial: null })} data-testid="cad-respondeu"><MessageCircle className="mr-2 h-5 w-5" />{nome} respondeu</Button>
            <Button variant="outline" className="h-12 text-base" disabled={busy || cad.etapa === "ligar"} title={cad.etapa === "ligar" ? "Faça a ligação primeiro" : ""}
              onClick={() => acao({ acao: "semresp" }, cad.status === "reat" || cad.dia >= 14 ? "Lead congelado" : `Dia ${cad.dia + 1} amanhã`)} data-testid="cad-semresp">
              {cad.status === "reat" || cad.dia >= 14 ? "Sem resposta: congelar" : `Sem resposta: Dia ${cad.dia + 1} amanhã`}
            </Button>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <ObjecaoBtn lid={ld.id} tel={tel} onDone={recarregar} />
            <Button size="sm" variant="ghost" className="text-xs text-muted-foreground" onClick={() => acao({ acao: "parar" }, "Lead tirado da cadência")} data-testid="cad-parar">Tirar da cadência</Button>
          </div>
        </>
      )}
      {!ativa && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-display text-lg font-semibold">Atendimento</p>
            <span className="rounded-full bg-secondary px-2 py-1 text-xs font-semibold">Nível {s.nivel} · {s.niveis[s.nivel]}</span>
          </div>
          {cad?.status === "cong" && <p className="flex items-start gap-2 rounded-lg bg-sky-50 p-2 text-sm text-sky-900"><Snowflake className="mt-0.5 h-4 w-4 shrink-0" />{cad.reativar_em ? `Congelado: volta para a programação do dia em ${dataBR(cad.reativar_em)}.` : "Congelado sem nova reativação (não respondeu às reativações)."}</p>}
          {cad?.status === "resp" && cad.resp_dia && <p className="text-sm text-muted-foreground">Respondeu {cad.resp_dia <= 14 ? `no Dia ${cad.resp_dia} da cadência` : "na reativação"}.</p>}
          {!fim && <ConversaTrilha lid={ld.id} conversa={s.conversa} onChange={recarregar} />}
          {!fim && (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => setResp({ inicial: null })} data-testid="cad-respondeu"><MessageCircle className="mr-1 h-4 w-4" />Cliente respondeu</Button>
              <ObjecaoBtn lid={ld.id} tel={tel} onDone={recarregar} />
              {s.ativo_geral && ld.corretor_id && cad?.status !== "cong" && <Button size="sm" variant="outline" disabled={busy} onClick={() => acao({ acao: "iniciar" }, "Lead na cadência: Dia 1 hoje")} data-testid="cad-iniciar">Colocar na cadência</Button>}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-1 text-xs">
            <span className="text-muted-foreground">Nível da resposta:</span>
            {s.niveis.map((n, i) => <button key={i} type="button" onClick={() => acao({ acao: "nivel", nivel: i })} className={`rounded-full border px-2 py-1 ${s.nivel === i ? "border-primary bg-primary text-primary-foreground" : ""}`} data-testid={`cad-nivel-${i}`}>{i} · {n}</button>)}
          </div>
        </>
      )}
      <RespostaDialog open={!!resp} onClose={() => setResp(null)} lid={ld.id} nome={nome} tel={tel} respostas={s.respostas} emCadencia={!!ativa} inicial={resp?.inicial ?? null} onDone={recarregar} />
    </section>
  );
}
