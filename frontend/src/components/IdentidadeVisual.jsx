import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, fileUrl } from "@/lib/api";
import { Card, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { recarregarIdentidade } from "@/components/Marca";

const TIPOS = [["principal", "Logo principal (fundo claro)"], ["escuro", "Logo para fundo escuro (opcional)"], ["icone", "Ícone quadrado (opcional — app/PWA e navegador)"]];

function Slot({ tipo, label, id, auto, reload }) {
  const [prev, setPrev] = useState(null);
  const [file, setFile] = useState(null);
  const [recortar, setRecortar] = useState(true);
  const escolher = (f) => {
    if (!f) return;
    if (f.size > 5 * 1024 * 1024) return toast.error("Máximo 5 MB");
    if (!/image\/(png|jpeg|svg\+xml)/.test(f.type)) return toast.error("Use PNG, JPG ou SVG");
    setFile(f); setPrev(URL.createObjectURL(f));
  };
  const enviar = async () => {
    const fd = new FormData(); fd.append("file", file); fd.append("recortar", recortar);
    try { await api.post(`/settings/identidade/${tipo}`, fd); toast.success("Logo salva — já vale em todo o sistema"); setFile(null); setPrev(null); reload(); recarregarIdentidade(); } catch (e) { toast.error(errMsg(e)); }
  };
  const restaurar = async () => { try { await api.post("/settings/identidade-restaurar", { tipo }); toast.success("Logo anterior restaurada"); reload(); recarregarIdentidade(); } catch (e) { toast.error(errMsg(e)); } };
  const src = prev || (id ? fileUrl(id) : auto ? fileUrl(auto) : null);
  return (
    <div className="rounded-xl border p-4" data-testid={`ident-${tipo}`}>
      <p className="mb-2 text-sm font-semibold">{label}</p>
      <div className="mb-3 grid grid-cols-2 gap-2">
        {["bg-white", "bg-[#0D3B2A]"].map((bg) => <div key={bg} className={`grid h-24 place-items-center rounded-lg border ${bg}`}>{src ? <img src={src} alt="" className="max-h-20 max-w-[90%] object-contain" data-testid={`ident-prev-${tipo}`} /> : <span className="text-xs text-muted-foreground">sem imagem</span>}</div>)}
      </div>
      {!id && auto && tipo === "icone" && <p className="mb-2 text-xs text-muted-foreground">Gerado automaticamente a partir da logo principal.</p>}
      <div className="flex flex-wrap items-center gap-2">
        <label className="cursor-pointer rounded-full border px-3 py-1 text-sm font-semibold text-primary hover:bg-primary/5">Escolher arquivo<input type="file" accept="image/png,image/jpeg,image/svg+xml" className="hidden" onChange={(e) => escolher(e.target.files[0])} data-testid={`ident-input-${tipo}`} /></label>
        {file && <><label className="flex items-center gap-1 text-xs"><Switch checked={recortar} onCheckedChange={setRecortar} data-testid={`ident-recortar-${tipo}`} />Recortar bordas vazias</label>
          <Button size="sm" onClick={enviar} data-testid={`ident-salvar-${tipo}`}>Salvar</Button></>}
        {id && <Button size="sm" variant="ghost" onClick={restaurar} data-testid={`ident-restaurar-${tipo}`}>Restaurar logo anterior</Button>}
      </div>
    </div>
  );
}

export function IdentidadeVisual() {
  const [d, setD] = useState(null);
  const load = () => api.get("/settings/identidade").then((r) => setD(r.data));
  useEffect(() => { load(); }, []);
  if (!d) return null;
  return (
    <Card className="space-y-3 sm:col-span-2" data-testid="identidade-visual">
      <p className="font-display font-semibold">Identidade visual</p>
      <p className="text-xs text-muted-foreground">PNG (de preferência fundo transparente), JPG ou SVG, até 5 MB. A logo vale para login, menu, dashboard, Sobre, PDFs de orçamento/proposta/contrato, e-mails e páginas públicas.</p>
      <div className="grid gap-3 lg:grid-cols-3">{TIPOS.map(([t, l]) => <Slot key={t} tipo={t} label={l} id={d[t]} auto={t === "icone" ? d.icone_auto_id : null} reload={load} />)}</div>
      {d.historico.length > 0 && <div className="text-xs text-muted-foreground" data-testid="ident-historico"><p className="font-semibold">Histórico</p>{d.historico.slice(0, 10).map((h, i) => <p key={i}>{new Date(h.em).toLocaleString("pt-BR")} · {h.tipo}{h.restaurada ? " (restaurada)" : ""} · {h.por}</p>)}</div>}
    </Card>
  );
}

export function SobreCfg() {
  const [c, setC] = useState(null);
  const [orig, setOrig] = useState(null);
  useEffect(() => { api.get("/sobre").then((r) => setOrig(r.data) || setC({ suporte_whatsapp: r.data.suporte_whatsapp, suporte_email: r.data.suporte_email, termos_url: r.data.termos_url, privacidade_url: r.data.privacidade_url, termos_texto: r.data.termos_texto, privacidade_texto: r.data.privacidade_texto })); }, []);
  if (!c) return null;
  const s = (k) => (v) => setC({ ...c, [k]: v });
  return (
    <Card className="grid gap-3 sm:col-span-2 sm:grid-cols-2" data-testid="sobre-cfg">
      <p className="font-display font-semibold sm:col-span-2">Tela Sobre, suporte e termos</p>
      <TextField label="WhatsApp do suporte" value={c.suporte_whatsapp} onChange={s("suporte_whatsapp")} testid="sobre-cfg-whatsapp" />
      <TextField label="E-mail do suporte" value={c.suporte_email} onChange={s("suporte_email")} testid="sobre-cfg-email" />
      <TextField label="Link externo dos Termos de Uso (opcional)" value={c.termos_url} onChange={s("termos_url")} testid="sobre-cfg-termos-url" />
      <TextField label="Link externo da Política de Privacidade (opcional)" value={c.privacidade_url} onChange={s("privacidade_url")} testid="sobre-cfg-priv-url" />
      <div><p className="mb-1 text-sm">Texto dos Termos de Uso</p><Textarea rows={5} value={c.termos_texto} onChange={(e) => s("termos_texto")(e.target.value)} data-testid="sobre-cfg-termos" /></div>
      <div><p className="mb-1 text-sm">Texto da Política de Privacidade (LGPD)</p><Textarea rows={5} value={c.privacidade_texto} onChange={(e) => s("privacidade_texto")(e.target.value)} data-testid="sobre-cfg-priv" /></div>
      <div><Button onClick={() => { const muda = ["termos", "privacidade"].some((k) => (c[`${k}_texto`] || "").trim() !== (orig?.[`${k}_texto`] || "").trim() || c[`${k}_url`] !== orig?.[`${k}_url`]); if (muda && !window.confirm("Os Termos/Política foram alterados. Ao salvar, é criada uma nova versão e TODOS os usuários terão de aceitar de novo no próximo acesso. Continuar?")) return; api.put("/config/sobre", c).then((r) => { toast.success(r.data?.nova_versao ? "Salvo – nova versão dos Termos/Política publicada" : "Salvo"); setOrig({ ...orig, ...c }); recarregarIdentidade(); }).catch((e) => toast.error(errMsg(e))); }} data-testid="sobre-cfg-salvar">Salvar</Button></div>
    </Card>
  );
}
