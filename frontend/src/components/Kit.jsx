import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export const PageHead = ({ title, sub, children }) => (
  <div className="rise mb-6 flex flex-wrap items-end justify-between gap-4">
    <div>
      <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">{title}</h1>
      {sub && <p className="mt-1 text-sm text-muted-foreground">{sub}</p>}
    </div>
    <div className="flex flex-wrap gap-2">{children}</div>
  </div>
);

export const Field = ({ label, children, className = "", title }) => (
  <div className={`space-y-1.5 ${className}`} title={title}>
    <Label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{label}</Label>
    {children}
  </div>
);

export const TextField = ({ label, value, onChange, testid, className, ...rest }) => (
  <Field label={label} className={className}>
    <Input value={value ?? ""} onChange={(e) => onChange(e.target.value)} data-testid={testid} {...rest} />
  </Field>
);

export const NativeSelect = ({ label, value, onChange, options, testid, className, placeholder = "Selecione…", disabled, allowEmpty = true }) => (
  <Field label={label} className={className}>
    <select data-testid={testid} value={value ?? ""} onChange={(e) => onChange(e.target.value)} disabled={disabled}
      className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring disabled:cursor-not-allowed disabled:opacity-50">
      {allowEmpty && <option value="">{placeholder}</option>}
      {options.map((o) => (typeof o === "string" ? <option key={o} value={o}>{o}</option> : <option key={o.value} value={o.value}>{o.label}</option>))}
    </select>
  </Field>
);

export const Card = ({ children, className = "", ...rest }) => (
  <div className={`rounded-xl border bg-card p-5 shadow-[0_1px_0_rgba(0,0,0,0.02)] ${className}`} {...rest}>{children}</div>
);

export const Stat = ({ label, value, tone = "", testid }) => (
  <Card className={`rise ${tone}`} data-testid={testid}>
    <p className="text-xs font-semibold uppercase tracking-wide opacity-70">{label}</p>
    <p className="mt-2 font-display text-3xl font-bold tabular">{value}</p>
  </Card>
);

export const STATUS_LABEL = { disponivel: "Disponível", reservado: "Reservado", vendido: "Vendido", indisponivel: "Indisponível", bloqueado: "Bloqueado" };

export const Empty = ({ children }) => <div className="rounded-xl border border-dashed p-10 text-center text-sm text-muted-foreground">{children}</div>;
