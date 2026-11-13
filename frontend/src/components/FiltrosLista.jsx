import { NativeSelect, Field } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { LimparFiltros } from "@/components/LimparFiltros";

export const VAZIO = { sit: "", de: "", ate: "" };

const dia = (iso) => (iso ? new Date(iso).toLocaleDateString("sv-SE") : "");

export const filtrar = (items, f, sitDe, dataDe) => items.filter((x) => {
  const d = dia(dataDe(x));
  return (!f.sit || sitDe(x) === f.sit) && (!f.de || d >= f.de) && (!f.ate || d <= f.ate);
});

export function FiltrosLista({ f, setF, opcoes, prefix, semSituacao = false, ativo, onLimpar }) {
  return (
    <div className="mb-4 flex flex-wrap items-end gap-3 rounded-xl border bg-card p-3" data-testid={`${prefix}-filtros`}>
      {!semSituacao && <div className="w-56"><NativeSelect label="Situação" value={f.sit} onChange={(v) => setF({ ...f, sit: v })} options={opcoes} placeholder="Todas" testid={`${prefix}-filtro-situacao`} /></div>}
      <Field label="De"><DateInput value={f.de} onChange={(v) => setF({ ...f, de: v })} max={f.ate || undefined} testid={`${prefix}-filtro-de`} /></Field>
      <Field label="Até"><DateInput value={f.ate} onChange={(v) => setF({ ...f, ate: v })} min={f.de || undefined} testid={`${prefix}-filtro-ate`} /></Field>
      {f.de && f.ate && f.ate < f.de && <p className="w-full text-xs text-red-700" data-testid={`${prefix}-filtro-periodo-erro`}>A data "Até" é anterior à data "De".</p>}
      <LimparFiltros testid={`${prefix}-limpar-filtros`} ativo={ativo ?? Object.values(f).some(Boolean)} onClick={onLimpar || (() => setF(VAZIO))} />
    </div>
  );
}
