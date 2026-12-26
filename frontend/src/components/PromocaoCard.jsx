import { useState } from "react";
import { toast } from "sonner";
import { BadgePercent } from "lucide-react";
import { api, errMsg, brl } from "@/lib/api";
import { limiteCorretor } from "@/lib/desconto";
import { useAuth } from "@/context/Auth";
import { Card, NativeSelect, TextField, Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";

const hojeISO = () => new Date().toISOString().slice(0, 10);
export const promoVigente = (p) => !!p?.ativa && p.inicio <= hojeISO() && hojeISO() <= p.fim;
export const fmtDesc = (tipo, v) => (tipo === "pct" ? `${String(v).replace(".", ",")}%` : brl(v));

/** Desconto promocional temporário + desconto máximo do corretor (edição: ADMINISTRADOR e GERENTE). */
export function PromocaoCard({ l, reload }) {
  const { user } = useAuth();
  const pode = ["ADMIN", "GERENTE"].includes(user?.role);
  const r = l.regras || {};
  const [f, setF] = useState(() => ({ ativa: false, nome: "", tipo: "valor", valor: "", inicio: "", fim: "", ...(r.promocao || {}), max_tipo: limiteCorretor(r).tipo, max_valor: limiteCorretor(r).valor || "" }));
  const s = (k) => (v) => setF({ ...f, [k]: v });
  const salvar = async () => {
    try {
      await api.put(`/loteamentos/${l.id}/promocao`, { ...f, valor: Number(String(f.valor).replace(",", ".")) || 0, max_valor: Number(String(f.max_valor).replace(",", ".")) || 0 });
      toast.success("Promoção e desconto máximo salvos"); reload();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const vig = promoVigente(r.promocao);
  return (
    <Card className="mt-6 space-y-3" data-testid="promocao-card">
      <div className="flex flex-wrap items-center gap-2">
        <p className="flex items-center gap-2 font-semibold"><BadgePercent className="h-5 w-5 text-primary" />Desconto promocional temporário</p>
        {r.promocao?.ativa && <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${vig ? "bg-emerald-100 text-emerald-800" : "bg-stone-200 text-stone-700"}`} data-testid="promocao-status">{vig ? `Vigente até ${r.promocao.fim.split("-").reverse().join("/")}` : "Fora do período"}</span>}
      </div>
      <label className="flex w-fit items-center gap-2 text-sm"><Switch checked={!!f.ativa} onCheckedChange={s("ativa")} disabled={!pode} data-testid="promocao-ativa" />Promoção ativa</label>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField label="Nome da promoção" value={f.nome} onChange={s("nome")} disabled={!pode} testid="promocao-nome" />
        <NativeSelect label="Tipo" value={f.tipo} onChange={s("tipo")} disabled={!pode} options={[{ value: "valor", label: "Valor (R$)" }, { value: "pct", label: "Percentual (%)" }]} testid="promocao-tipo" />
        <TextField label={f.tipo === "pct" ? "Desconto (%)" : "Desconto (R$)"} inputMode="decimal" value={String(f.valor)} onChange={s("valor")} disabled={!pode} testid="promocao-valor" />
        <Field label="Início"><input type="date" className="h-10 w-full rounded-md border px-2 text-sm" value={f.inicio} onChange={(e) => s("inicio")(e.target.value)} disabled={!pode} data-testid="promocao-inicio" /></Field>
        <Field label="Fim"><input type="date" className="h-10 w-full rounded-md border px-2 text-sm" value={f.fim} onChange={(e) => s("fim")(e.target.value)} disabled={!pode} data-testid="promocao-fim" /></Field>
      </div>
      <p className="text-xs text-muted-foreground">Entra sozinho nas simulações e propostas (por lote ou por valor) só entre o início e o fim; fora do período some. Soma com o desconto do corretor: o cliente recebe a promoção mais o desconto do corretor (este limitado ao máximo abaixo). O botão "Aplicar desconto de tabela" continua permitindo desligar.</p>
      <p className="pt-2 font-semibold">Desconto máximo que o corretor pode conceder</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <NativeSelect label="Tipo" value={f.max_tipo} onChange={s("max_tipo")} disabled={!pode} options={[{ value: "pct", label: "Percentual (%)" }, { value: "valor", label: "Valor (R$)" }]} testid="desconto-max-tipo" />
        <TextField label={f.max_tipo === "pct" ? "Máximo (%)" : "Máximo (R$)"} inputMode="decimal" value={String(f.max_valor)} onChange={s("max_valor")} disabled={!pode} testid="desconto-max-valor" />
      </div>
      <p className="text-xs text-muted-foreground">Acima do máximo a simulação fica bloqueada até o gerente aprovar o desconto pedido (gerente e administrador não têm limite). Vazio ou 0 = sem desconto do corretor: o campo de desconto não aparece na simulação.</p>
      {pode ? <Button onClick={salvar} data-testid="promocao-salvar">Salvar promoção e limite</Button> : <p className="text-xs text-muted-foreground">Somente ADMINISTRADOR e GERENTE alteram.</p>}
      {r.promocao?.por && <p className="text-xs text-muted-foreground" data-testid="promocao-info">Última alteração: {r.promocao.por}</p>}
    </Card>
  );
}
