import { Button } from "@/components/ui/button";
import { brl } from "@/lib/api";
import { useEffect, useState } from "react";
import { PencilLine } from "lucide-react";
import { DateInput } from "@/components/Inputs";
import { MoneyInput } from "@/components/RodadaCrm";
import { addMes, diasDe, erroData, hojeISO, manterDatas, noDia, seguirData } from "@/lib/datasPlano";

export const isImob = (nome, regras) => {
  if (regras?.boletos_partes?.length) return regras.boletos_partes.includes(nome);
  const n = (nome || "").toLowerCase();
  return (n.includes("imobili") || n.includes("intermedia") || n.includes("luh")) && !n.includes("ideal");
};
/** Máximo de parcelas no parcelamento manual: Botânico (tem max_parc_*) vai de 1 a 6; demais até 12. */
export const maxParcelas = (regras, tipo = "imob") => {
  if (regras?.max_parc_loteadora == null && regras?.max_parc_intermediacao == null) return 12;
  const m = Number(tipo === "imob" ? regras.max_parc_intermediacao : regras.max_parc_loteadora) || 6;
  return Math.max(1, Math.min(6, m));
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

export const acharParte = (res, regras, tipo = "imob") => {
  const partes = res?.entrada?.partes || [];
  if (tipo === "imob") return partes.find((x) => isImob(x.nome, regras));
  const c = partes.filter((x) => !isImob(x.nome, regras) && !(x.nome || "").toLowerCase().includes("ideal") && x.parcelas?.length);
  return c.reduce((a, x) => (!a || x.parcelas.length > a.parcelas.length ? x : a), null);
};

export const qtdMudou = (res, regras, prev, next, tipo = "imob") => (prev?.length || acharParte(res, regras, tipo)?.parcelas?.length || 0) !== (next?.length || 0);

export const difImob = (res, value, regras, tipo = "imob") => {
  const parte = acharParte(res, regras, tipo);
  if (!parte || !value?.length) return 0;
  return r2(value.reduce((s, x) => s + (Number(x.valor) || 0), 0) - parte.valor);
};

/** Unique, entrada toda no ato: a 1ª parcela da loteadora é o Ato Urba e não pode ficar menor que ele (mesma regra do backend _parcelas_edit). */
export const abaixoAtoUrba = (res, value, regras) => {
  const parte = acharParte(res, regras, "lot");
  return parte?.nome === "Ato Urba" && !!value?.length && (Number(value[0].valor) || 0) < parte.valor - 0.005;
};

/** Divide a parte em N parcelas iguais (a última absorve o centavo), mensais a partir do 1º vencimento atual. */
export const parcelar = (total, lista, n) => {
  const d0 = lista[0]?.vencimento || "";
  const out = Array.from({ length: n }, (_, k) => ({ valor: 0, editada: false, vencimento: d0 ? addMes(d0, k) : "" }));
  return redistribuir(total, out);
};

// pedeAutorizacao (simulação): dia fora dos permitidos é aceito e vira crítica no cálculo, que o gerente pode autorizar
export default function ParcelasImob({ res, regras, value, onChange, readOnly, tipo = "imob", dia, pedeAutorizacao }) {
  const [errs, setErrs] = useState({});
  useEffect(() => setErrs({}), [JSON.stringify(value || [])]); // eslint-disable-line
  const parte = acharParte(res, regras, tipo);
  if (!parte) return null;
  const T = tipo === "imob" ? "parcela-imob" : "parcela-lot";
  const G = T.replace("parcela", "parcelas");
  const rot = tipo === "imob" ? "imobiliária" : "loteadora/construtora";
  const base = value?.length ? value : parte.parcelas.map((x) => ({ valor: x.valor, vencimento: iso(x.vencimento), editada: false, ...(x.data_ajustada ? { data_ajustada: true } : {}), ...(x.data_seguida ? { data_seguida: true } : {}) }));
  // Unique: a data sugerida é a da Urba (vem do cálculo); a ajustada à mão fica como o usuário escolheu
  const lista = parte.datas_urba ? base.map((x, i) => (x.data_ajustada || x.data_seguida ? x : { ...x, vencimento: iso(parte.parcelas[i]?.vencimento) || x.vencimento })) : base;
  const soma = r2(lista.reduce((s, x) => s + (Number(x.valor) || 0), 0));
  const dif = r2(soma - parte.valor);
  const abaixoAto = tipo === "lot" && !readOnly && abaixoAtoUrba(res, lista, regras);
  const iguais = lista.every((x) => Math.abs(x.valor - lista[0].valor) < 0.005);
  const setValor = (i, v) => {
    const n = lista.map((x, k) => (k === i ? { ...x, valor: v === "" ? "" : Number(v), editada: true } : x));
    onChange(redistribuir(parte.valor, n, i + 1));
  };
  const setData = (i, v) => {
    const e = erroData(v, i, pedeAutorizacao ? [] : diasDe(regras), hojeISO(), lista[i - 1]?.vencimento);
    setErrs({ ...errs, [i]: e });
    if (!e) onChange(seguirData(lista, i, v, diasDe(regras)));
  };
  const setQtd = (n) => {
    const novas = parcelar(parte.valor, lista, n);
    onChange(manterDatas(novas, lista, diasDe(regras)) || noDia(novas, dia, diasDe(regras), hojeISO()));
  };
  return (
    <div className="mt-4 rounded-xl border p-4" data-testid={G}>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold">{/^parcelas/i.test(parte.nome) ? parte.nome : `Parcelas da ${parte.nome}`} — {brl(parte.valor)} {iguais && lista.length > 1 && <span className="font-normal text-muted-foreground">({lista.length} × {brl(lista[0].valor)})</span>}</p>
        {!readOnly && <div className="flex items-center gap-2">
          <label className="flex items-center gap-1 text-xs">Parcelar em
            <select value={lista.length} onChange={(e) => setQtd(Number(e.target.value))} className="rounded border px-1 py-1 text-sm" data-testid={`${G}-qtd`}>{Array.from({ length: maxParcelas(regras, tipo) }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
          <Button size="sm" variant="outline" type="button" onClick={() => onChange(redistribuir(parte.valor, lista.map((x) => ({ ...x, editada: false }))))} data-testid={`${G}-redistribuir`}>Redistribuir igualmente</Button>
        </div>}
      </div>
      <div className="grid gap-2 lg:grid-cols-2">
        {lista.map((x, i) => (
          <div key={i} className={`flex flex-wrap items-center gap-2 rounded-lg border p-2 ${x.editada ? "border-amber-400 bg-amber-50" : ""}`} data-testid={`${T}-${i}`}>
            <span className="w-6 text-xs font-semibold">{i + 1}ª</span>
            <div className="w-36 tabular"><MoneyInput value={x.valor} disabled={readOnly} onChange={(v) => setValor(i, v)} testid={`${T}-valor-${i}`} /></div>
            {readOnly ? <span className="text-xs">{(x.vencimento || "").split("-").reverse().join("/")}</span> : <DateInput value={x.vencimento} onChange={(v) => setData(i, v)} testid={`${T}-data-${i}`} />}
            {x.data_ajustada && <PencilLine className="h-4 w-4 shrink-0 text-amber-600" title="Data ajustada manualmente" data-testid={`${T}-ajustada-${i}`} />}
            {errs[i] && <span className="w-full text-xs font-semibold text-red-600" data-testid={`${T}-data-erro-${i}`}>{errs[i]}</span>}
          </div>
        ))}
      </div>
      {!readOnly && lista.length > 1 && <p className="mt-2 text-xs text-muted-foreground" data-testid={`${G}-datas-dica`}>Ao mudar uma data, as parcelas seguintes vão para o mesmo dia nos meses seguintes. Cada data continua editável.</p>}
      {abaixoAto && <p className="mt-2 text-sm font-semibold text-red-600" role="alert" data-testid={`${G}-ato-urba-erro`}>O valor da entrada ({brl(Number(lista[0].valor) || 0)}) não pode ser menor que o Ato Urba ({brl(parte.valor)}). {pedeAutorizacao ? (Math.abs(dif) >= 0.01 ? "Para pedir a autorização do gerente, divida o que falta em mais parcelas." : "Só com a autorização do gerente.") : "Salvar e enviar ficam bloqueados."}</p>}
      {parte.datas_urba && <p className="mt-2 text-xs text-muted-foreground" data-testid={`${G}-datas-urba`}>As parcelas da imobiliária vencem nas mesmas datas das parcelas da Urba, a não ser que você mude a data.</p>}
      {(!abaixoAto || pedeAutorizacao) && Math.abs(dif) >= 0.01 && <p className="mt-2 text-sm font-semibold text-red-600" data-testid={`${G}-diferenca`}>Diferença de {brl(Math.abs(dif))} {dif > 0 ? "a mais" : "a menos"}: a soma ({brl(soma)}) deve ser igual à parte da {rot}. Salvar e enviar ficam bloqueados.</p>}
    </div>
  );
}
