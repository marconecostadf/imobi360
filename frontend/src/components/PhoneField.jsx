import { Input } from "@/components/ui/input";
import { Field } from "@/components/Kit";
import { PAISES, splitPhone, maskPhone, maskLocal, REGIONAL } from "@/lib/api";

// Telefone com país: Brasil (+55) mascarado (71) 99999-9999; demais países gravados como "+CC número".
export const PhoneInput = ({ value, onChange, testid, placeholder, className = "" }) => {
  const [cc0, n] = splitPhone(value);
  const cc = !value && REGIONAL.pais_padrao !== "55" ? REGIONAL.pais_padrao : cc0;
  const emit = (c, num) => onChange(c === "55" ? maskPhone(num) : maskPhone(`+${c}${num.replace(/\D/g, "")}`));
  return (
    <div className={`flex flex-wrap gap-1 ${className}`}>
      <select className="h-9 w-[3.75rem] shrink-0 rounded-md border bg-background px-1 text-sm" value={cc} onChange={(e) => emit(e.target.value, n)} data-testid={`${testid}-pais`} aria-label="País" title={PAISES.find((p) => p[0] === cc)?.[1] || `+${cc}`}>
        {PAISES.map(([c, nome]) => <option key={c} value={c}>{`+${c} ${nome}`}</option>)}
        {!PAISES.some((p) => p[0] === cc) && <option value={cc}>{`+${cc}`}</option>}
      </select>
      <Input inputMode="tel" placeholder={placeholder || (cc === "55" ? "(00) 00000-0000" : REGIONAL.masks[cc]?.cel || "número")} value={cc === "55" ? maskPhone(n) : maskLocal(cc, n)}
        className="min-w-[8rem] flex-1 basis-0 px-2" onChange={(e) => emit(cc, e.target.value)} data-testid={testid} />
    </div>
  );
};

export const PhoneField = ({ label, className, ...rest }) => <Field label={label} className={className}><PhoneInput {...rest} /></Field>;
