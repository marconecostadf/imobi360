import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ExternalLink, Star } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Card, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

// Site da imobiliária: o que está marcado aqui aparece no site na hora (o site lê o cadastro a cada visita).
export const ETIQUETAS = ["", "Lançamento", "Em obras", "Pronto para morar", "Pronto para construir", "Últimas unidades"];

export function DestaqueSwitch({ tipo, id, site, reload, testid }) {
  const mudar = async (on) => { try { await api.post("/site/destaque", { tipo_item: tipo, id, on }); toast.success(on ? "Em destaque no site" : "Fora dos destaques"); reload?.(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <label className="flex items-center gap-2 text-sm font-semibold" title={site?.on ? "" : "Publique no site primeiro"}>
      <Switch checked={!!site?.destaque} disabled={!site?.on} onCheckedChange={mudar} data-testid={testid || "site-destaque"} />
      <Star className="h-4 w-4 text-amber-500" />Destaque no site
    </label>
  );
}

// Produto (loteamento/empreendimento): publicar, etiqueta e destaque.
export function SiteProduto({ l, pode, reload }) {
  const s = l.site || {};
  const pub = async (on, etiqueta) => { try { await api.post(`/loteamentos/${l.id}/site`, { on, ...(etiqueta !== undefined ? { etiqueta } : {}) }); toast.success(etiqueta !== undefined ? "Etiqueta salva" : on ? "Publicado no site" : "Retirado do site"); reload?.(); } catch (e) { toast.error(errMsg(e)); } };
  if (l.parent_id) return null;
  return (
    <div className="rounded-lg border bg-secondary/40 p-3 text-sm" data-testid="lot-site">
      <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 font-semibold"><Switch checked={!!s.on} disabled={!pode} onCheckedChange={(on) => pub(on)} data-testid="lot-site-on" />Publicar no site</label>
        {pode && <DestaqueSwitch tipo="produto" id={l.id} site={s} reload={reload} testid="lot-site-destaque" />}
        <label className="flex items-center gap-2">Etiqueta
          <select className="h-8 rounded-md border bg-white px-2" value={s.etiqueta || ""} disabled={!pode || !s.on} onChange={(e) => pub(true, e.target.value)} data-testid="lot-site-etiqueta">
            {ETIQUETAS.map((e) => <option key={e} value={e}>{e || "Nenhuma"}</option>)}
          </select>
        </label>
        {s.on && <a href={`/site/empreendimento/${l.id}`} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-xs font-semibold text-primary underline" data-testid="lot-site-ver">Ver no site <ExternalLink className="h-3 w-3" /></a>}
      </div>
      <p className="mt-1 text-xs text-muted-foreground">No site aparecem as fotos da pasta "Fotos e vídeos", a descrição, os diferenciais e o "a partir de" da tabela. Quando todos os lotes forem vendidos, a foto ganha a faixa VENDIDO.{s.por ? ` Última alteração: ${s.por}.` : ""}</p>
    </div>
  );
}

// Configurações → Site
export function SiteCfg() {
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/config/site").then((r) => setC({ ...r.data, dominiosTxt: (r.data.dominios || []).join("\n") })).catch((e) => toast.error(errMsg(e))); }, []);
  if (!c) return null;
  const salvar = async () => {
    try { const r = await api.put("/config/site", { ...c, dominios: c.dominiosTxt.split(/[\n,; ]+/).filter(Boolean) }); setC({ ...c, dominios: r.data.dominios, dominiosTxt: r.data.dominios.join("\n") }); toast.success("Site salvo"); } catch (e) { toast.error(errMsg(e)); }
  };
  const previa = `/site?imob=${c.imobiliaria_id}`;
  return (
    <Card className="max-w-2xl space-y-4" data-testid="site-cfg">
      <div>
        <h3 className="font-display text-lg font-semibold">Site de imóveis</h3>
        <p className="text-sm text-muted-foreground">O site mostra os imóveis e produtos marcados "Publicar no site". Vendido ganha a faixa VENDIDO; desmarcado, suspenso ou excluído sai do site na hora. Contatos do site entram como lead com a origem "Site da imobiliária".</p>
        <a href={previa} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-primary underline" data-testid="site-cfg-previa">Ver o site <ExternalLink className="h-3.5 w-3.5" /></a>
      </div>
      <div>
        <p className="mb-1 text-sm font-medium">Domínios do site (um por linha)</p>
        <Textarea rows={2} value={c.dominiosTxt} onChange={(e) => setC({ ...c, dominiosTxt: e.target.value })} placeholder="luhimoveis.com.br" data-testid="site-cfg-dominios" />
        <p className="mt-1 text-xs text-muted-foreground">Com e sem "www" valem igual. Depois de salvar, aponte o domínio para o endereço do sistema no ar (no provedor do domínio e no painel de publicação).</p>
      </div>
      <TextField label="WhatsApp do site (se vazio, usa o da imobiliária)" value={c.whatsapp} onChange={(v) => setC({ ...c, whatsapp: v })} testid="site-cfg-whats" />
      <TextField label="Frase de abertura" value={c.titulo} onChange={(v) => setC({ ...c, titulo: v })} testid="site-cfg-titulo" />
      <div><p className="mb-1 text-sm font-medium">Sobre a imobiliária (rodapé)</p><Textarea rows={4} value={c.sobre} onChange={(e) => setC({ ...c, sobre: e.target.value })} data-testid="site-cfg-sobre" /></div>
      <label className="flex items-center gap-3 text-sm font-medium">Cor principal <input type="color" value={c.cor || "#0f766e"} onChange={(e) => setC({ ...c, cor: e.target.value })} data-testid="site-cfg-cor" /></label>
      <Button className="rounded-full" onClick={salvar} data-testid="site-cfg-salvar">Salvar</Button>
    </Card>
  );
}
