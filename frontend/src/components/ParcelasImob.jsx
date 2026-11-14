import { Button } from "@/components/ui/button";
import { brl } from "@/lib/api";
import { DateInput } from "@/components/Inputs";

export const isImob = (nome, regras) => {
  if (regras?.boletos_partes?.length) return regras.boletos_partes.includes(nome);
  const n = (nome || "").toLowerCase();
  return (n.includes("imobili") || n.includes("intermedia") || n.includes("luh")) && !n.includes("ideal");
};
const r2 = (x) => Math.round((x + Number.EPSILON) * 100) / 100;
const iso = (br) => (br && br.includes("/") ? br.split("/").reverse().join("-") : br);

export const redistribuir = (total, lista, desde = 0) => {
  const out = lista.map((x) => ({ ...x }));
  const fixos = out.reduce((s, x, i) => s + (i < desde || x.editada ? Number(x.valor) || 0 : 0), 0);
  const livres = out.map((x, i) => i).filter((i) => i >= desde && !out[i].editada);
  const resto = r2(total - fixos);
  livres.forEach((i, k) => { out[i].valor = k === livres.length - 1 ? r2(resto - r2(resto / livres.length) * (livres.length - 1)) : r2(resto / livres.length); });
  return out;
};

export const difImob = (res, value, regras) => {
  const parte = res?.entrada?.partes?.find((x) => isImob(x.nome, regras));
  if (!parte || !value?.length) return 0;
  return r2(value.reduce((s, x) => s + (Number(x.valor) || 0), 0) - parte.valor);
};

export default function ParcelasImob({ res, regras, value, onChange, readOnly }) {
  const parte = res?.entrada?.partes?.find((x) => isImob(x.nome, regras));
  if (!parte) return null;
  const lista = value?.length ? value : parte.parcelas.map((x) => ({ valor: x.valor, vencimento: iso(x.vencimento), editada: false }));
  const soma = r2(lista.reduce((s, x) => s + (Number(x.valor) || 0), 0));
  const dif = r2(soma - parte.valor);
  const iguais = lista.every((x) => Math.abs(x.valor - lista[0].valor) < 0.005);
  const setValor = (i, v) => {
    const n = lista.map((x, k) => (k === i ? { ...x, valor: v === "" ? "" : Number(v), editada: true } : x));
    onChange(redistribuir(parte.valor, n, i + 1));
  };
  const setData = (i, v) => onChange(lista.map((x, k) => (k === i ? { ...x, vencimento: v } : x)));
  return (
    <div className="mt-4 rounded-xl border p-4" data-testid="parcelas-imob">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold">Parcelas da {parte.nome} — {brl(parte.valor)} {iguais && <span className="font-normal text-muted-foreground">({lista.length} × {brl(lista[0].valor)})</span>}</p>
        {!readOnly && <Button size="sm" variant="outline" type="button" onClick={() => onChange(redistribuir(parte.valor, lista.map((x) => ({ ...x, editada: false }))))} data-testid="parcelas-imob-redistribuir">Redistribuir igualmente</Button>}
      </div>
      <div className="grid gap-2 lg:grid-cols-2">
        {lista.map((x, i) => (
          <div key={i} className={`flex items-center gap-2 rounded-lg border p-2 ${x.editada ? "border-amber-400 bg-amber-50" : ""}`} data-testid={`parcela-imob-${i}`}>
            <span className="w-6 text-xs font-semibold">{i + 1}ª</span>
            <input type="number" step="0.01" min="0.01" disabled={readOnly} value={x.valor} onChange={(e) => setValor(i, e.target.value)} className="w-28 rounded border px-2 py-1 text-sm tabular" data-testid={`parcela-imob-valor-${i}`} />
            {readOnly ? <span className="text-xs">{(x.vencimento || "").split("-").reverse().join("/")}</span> : <DateInput value={x.vencimento} onChange={(v) => setData(i, v)} testid={`parcela-imob-data-${i}`} />}
          </div>
        ))}
      </div>
      {Math.abs(dif) >= 0.01 && <p className="mt-2 text-sm font-semibold text-red-600" data-testid="parcelas-imob-diferenca">Diferença de {brl(Math.abs(dif))} {dif > 0 ? "a mais" : "a menos"}: a soma ({brl(soma)}) deve ser igual à parte da imobiliária. Salvar e enviar ficam bloqueados.</p>}
    </div>
  );
}
