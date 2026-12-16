// Localizações do produto (ex.: "Stand Unique", "Obras Unique", "Condomínio Unique"), cada uma com o seu ponto
// e um botão para compartilhar com o cliente pelo WhatsApp. Gerente e acima cadastram; todos que veem o produto compartilham.
// Uma rotina só: a localização marcada como "Ponto do plantão" é a que vale para a escala e o "Estou no plantão".
import { useState } from "react";
import { toast } from "sonner";
import { MapPin, MessageCircle, Copy, Pencil, Trash2, Plus, Flag } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { abrirWhats } from "@/lib/whats";
import { pegarGps } from "@/lib/gps";
import { mapaPonto, useConferirPonto } from "@/components/ConferirPonto";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";

// Lê coordenadas de um link do Google Maps ou de um texto "-15.79, -47.88"
export function lerCoordenadas(txt) {
  const s = String(txt || "").trim();
  const pino = s.match(/!3d(-?\d+(?:\.\d+)?)!4d(-?\d+(?:\.\d+)?)/); // ponto exato do lugar marcado
  const m = pino || s.match(/(-?\d{1,2}\.\d+)\s*,\s*(-?\d{1,3}\.\d+)/);
  if (!m) return null;
  const lat = +(+m[1]).toFixed(6), lng = +(+m[2]).toFixed(6);
  if (Number.isNaN(lat) || Number.isNaN(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180 || (lat === 0 && lng === 0)) return null;
  return { lat, lng };
}

export const textoLocal = (nome, lat, lng) => `📍 *${nome}*\n${mapaPonto(lat, lng)}`;

export function compartilharWhats(nome, lat, lng) {
  abrirWhats(`https://wa.me/?text=${encodeURIComponent(textoLocal(nome, lat, lng))}`);
}

export async function copiarLocal(nome, lat, lng) {
  try { await navigator.clipboard.writeText(textoLocal(nome, lat, lng)); toast.success("Localização copiada"); } catch { toast.error("Não foi possível copiar"); }
}

function FormLocal({ l, item, onClose, reload }) {
  const [nome, setNome] = useState(item?.nome || "");
  const [coord, setCoord] = useState(item ? `${item.lat}, ${item.lng}` : "");
  const [precisao, setPrecisao] = useState(item?.precisao_m ?? null);
  const primeira = !(l.localizacoes || []).some((o) => o.plantao);
  const [plantao, setPlantao] = useState(item ? !!item.plantao : primeira);
  const [busy, setBusy] = useState(false);
  const [dlgPonto, conferir] = useConferirPonto();
  const p = lerCoordenadas(coord);
  const gravar = async (ponto) => {
    const body = { nome: nome.trim(), lat: ponto.lat, lng: ponto.lng, precisao: ponto.precisao ?? null, plantao };
    try {
      if (item) await api.put(`/loteamentos/${l.id}/localizacoes/${item.id}`, body);
      else await api.post(`/loteamentos/${l.id}/localizacoes`, body);
      toast.success(item ? "Localização atualizada" : "Localização cadastrada");
      reload?.(); onClose();
    } catch (e) { toast.error(errMsg(e)); throw e; }
  };
  const salvar = () => {
    if (!nome.trim()) { toast.error("Informe o nome da localização"); return; }
    if (!p) { toast.error("Colete pelo GPS ou cole um link/coordenadas do Google Maps"); return; }
    const ponto = { ...p, precisao };
    conferir({ ...ponto, titulo: `Conferir a localização "${nome.trim()}"`, detalhe: "Confira se o ponto está no lugar certo antes de salvar.", rotulo: "Conferi, salvar localização", onSalvar: () => gravar(ponto) });
  };
  const gps = async () => {
    setBusy(true);
    try { const g = await pegarGps(); setCoord(`${g.lat}, ${g.lng}`); setPrecisao(g.precisao); toast.success(`Localização coletada (±${g.precisao} m)`); }
    catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="w-[calc(100%-1.5rem)] max-w-md rounded-lg" data-testid="local-nomeado-dialog">
        {dlgPonto}
        <DialogHeader>
          <DialogTitle>{item ? "Editar localização" : "Nova localização"}</DialogTitle>
          <DialogDescription>Dê um nome que o cliente entenda (ex.: Stand {l.nome}, Obras {l.nome}, Condomínio {l.nome}).</DialogDescription>
        </DialogHeader>
        <label className="text-sm font-medium">Nome
          <Input className="mt-1" value={nome} maxLength={60} onChange={(e) => setNome(e.target.value)} placeholder={`Stand ${l.nome}`} data-testid="local-nomeado-nome" />
        </label>
        <Button variant="outline" disabled={busy} onClick={gps} data-testid="local-nomeado-gps"><MapPin className="mr-1 h-4 w-4" />{busy ? "Obtendo localização…" : "Coletar pelo GPS (estou no local)"}</Button>
        <label className="text-sm font-medium">Ou cole o link do Google Maps / coordenadas
          <Input className="mt-1" value={coord} onChange={(e) => { setCoord(e.target.value); setPrecisao(null); }} placeholder="-15.793889, -47.882778" data-testid="local-nomeado-coord" />
        </label>
        {coord && !p && <p className="text-xs text-red-700" data-testid="local-nomeado-coord-invalida">Não encontrei as coordenadas. Links curtos (maps.app.goo.gl) não trazem o ponto: abra o link, toque no ponto e copie as coordenadas que aparecem (ex.: -15.793889, -47.882778).</p>}
        <label className="flex items-start gap-2 text-sm" data-testid="local-nomeado-plantao-label">
          <input type="checkbox" className="mt-1" checked={plantao} disabled={!!item?.plantao || primeira} onChange={(e) => setPlantao(e.target.checked)} data-testid="local-nomeado-plantao" />
          <span><b>Ponto do plantão</b><span className="block text-xs text-muted-foreground">{item?.plantao ? "Esta é a localização do plantão. Para trocar, marque outra." : primeira ? "A primeira localização já vira o ponto do plantão." : "Vale para a escala e para o \"Estou no plantão\" (substitui o ponto atual)."}</span></span>
        </label>
        {p && <p className="text-xs text-muted-foreground">📍 {p.lat}, {p.lng}{precisao != null ? ` · ±${precisao} m` : ""} · <a className="text-primary underline" href={mapaPonto(p.lat, p.lng)} target="_blank" rel="noreferrer">Ver no mapa</a></p>}
        <div className="flex gap-2">
          <Button className="flex-1" onClick={salvar} disabled={!nome.trim() || !p} data-testid="local-nomeado-salvar">Salvar</Button>
          <Button variant="ghost" className="flex-1" onClick={onClose}>Cancelar</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export default function LocaisProduto({ l, pode, reload }) {
  const [form, setForm] = useState(null); // null | {} (nova) | item (editar)
  const locais = l.localizacoes || [];
  const marcar = async (it) => {
    if (!window.confirm(`Usar "${it.nome}" como ponto do plantão (escala e "Estou no plantão")?`)) return;
    try { await api.put(`/loteamentos/${l.id}/localizacoes/${it.id}`, { nome: it.nome, lat: it.lat, lng: it.lng, plantao: true }); toast.success(`"${it.nome}" é o ponto do plantão`); reload?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  const excluir = async (it) => {
    if (!window.confirm(`Excluir a localização "${it.nome}"?`)) return;
    try { await api.delete(`/loteamentos/${l.id}/localizacoes/${it.id}`); toast.success("Localização excluída"); reload?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div data-testid="locais-produto">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <b>Localizações do produto</b>
        {pode && <Button size="sm" variant="outline" onClick={() => setForm({})} data-testid="local-nomeado-novo"><Plus className="mr-1 h-4 w-4" />Nova localização</Button>}
      </div>
      {!locais.length && <p className="font-semibold text-red-700" data-testid="lot-sem-localizacao">📍 Produto sem localização cadastrada</p>}
      {locais.length > 0 && !locais.some((o) => o.plantao) && <p className="text-xs font-semibold text-red-700" data-testid="lot-sem-ponto-plantao">Nenhuma localização marcada como ponto do plantão.</p>}
      {pode && <p className="mb-2 text-xs text-muted-foreground">Cadastre os pontos (stand, obras, condomínio...) pelo GPS do celular, no próprio local, ou colando o link do Google Maps. Todas podem ser enviadas ao cliente pelo WhatsApp. A marcada como <b>Ponto do plantão</b> também vale para a escala e o "Estou no plantão".</p>}
      <ul className="space-y-2">
        {locais.map((it) => (
          <li key={it.id} className="flex flex-wrap items-center gap-2 rounded-md bg-background p-2" data-testid={`local-nomeado-${it.id}`}>
            <span className="min-w-0 flex-1">📍 <b>{it.nome}</b>{it.plantao && <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800" data-testid="local-nomeado-badge-plantao">Ponto do plantão</span>}
              <span className="block text-xs text-muted-foreground">{it.lat}, {it.lng}{it.precisao_m != null ? ` (±${it.precisao_m} m)` : ""}{it.por ? ` · ${it.por}` : ""} · <a className="text-primary underline" href={mapaPonto(it.lat, it.lng)} target="_blank" rel="noreferrer">Ver no mapa</a></span>
            </span>
            <Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => compartilharWhats(it.nome, it.lat, it.lng)} data-testid="local-nomeado-whats"><MessageCircle className="mr-1 h-4 w-4" />Compartilhar</Button>
            <Button size="icon" variant="ghost" title="Copiar" onClick={() => copiarLocal(it.nome, it.lat, it.lng)} data-testid="local-nomeado-copiar"><Copy className="h-4 w-4" /></Button>
            {pode && !it.plantao && <Button size="icon" variant="ghost" title="Usar como ponto do plantão" onClick={() => marcar(it)} data-testid="local-nomeado-marcar-plantao"><Flag className="h-4 w-4" /></Button>}
            {pode && <Button size="icon" variant="ghost" title="Editar" onClick={() => setForm(it)} data-testid="local-nomeado-editar"><Pencil className="h-4 w-4" /></Button>}
            {pode && !it.plantao && <Button size="icon" variant="ghost" title="Excluir" onClick={() => excluir(it)} data-testid="local-nomeado-excluir"><Trash2 className="h-4 w-4 text-red-600" /></Button>}
          </li>
        ))}
      </ul>
      {form && <FormLocal l={l} item={form.id ? form : null} onClose={() => setForm(null)} reload={reload} />}
    </div>
  );
}
