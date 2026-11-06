import { useState } from "react";
import { Eye, EyeOff, CalendarDays } from "lucide-react";
import { ptBR } from "date-fns/locale";
import { Input } from "@/components/ui/input";
import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export const PasswordInput = ({ testid, className = "", ...rest }) => {
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <Input {...rest} type={show ? "text" : "password"} data-testid={testid} className={`pr-10 ${className}`} />
      <button type="button" tabIndex={-1} onClick={() => setShow((s) => !s)} aria-label={show ? "Ocultar senha" : "Mostrar senha"}
        className="absolute inset-y-0 right-0 flex w-10 items-center justify-center text-muted-foreground transition-colors hover:text-foreground" data-testid={`${testid}-toggle`}>
        {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  );
};

const toBR = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "");
const fromBR = (s) => { const m = s.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : null; };
const toDate = (iso) => { if (!iso) return undefined; const [y, m, d] = iso.slice(0, 10).split("-").map(Number); return new Date(y, m - 1, d); };
const isoOf = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const maskD = (v) => v.replace(/\D/g, "").slice(0, 8).replace(/(\d{2})(\d)/, "$1/$2").replace(/(\d{2})\/(\d{2})(\d)/, "$1/$2/$3");

// Campo de data dd/mm/aaaa com calendário; min/max em ISO, allowedDays = dias do mês permitidos.
export const DateInput = ({ value, onChange, testid, min, max, allowedDays, required }) => {
  const [txt, setTxt] = useState(null);
  const [open, setOpen] = useState(false);
  const disabled = (d) => (min && isoOf(d) < min) || (max && isoOf(d) > max) || (allowedDays?.length && !allowedDays.includes(d.getDate()));
  const shown = txt ?? toBR(value);
  return (
    <div className="flex gap-1">
      <Input value={shown} placeholder="dd/mm/aaaa" inputMode="numeric" required={required} data-testid={testid}
        onChange={(e) => { const t = maskD(e.target.value); setTxt(t); const iso = fromBR(t); if (iso) onChange(iso); else if (!t) onChange(""); }}
        onBlur={() => setTxt(null)} />
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <button type="button" className="flex h-9 w-10 shrink-0 items-center justify-center rounded-md border transition-colors hover:bg-secondary" aria-label="Abrir calendário" data-testid={`${testid}-calendar-btn`}>
            <CalendarDays className="h-4 w-4" />
          </button>
        </PopoverTrigger>
        <PopoverContent className="w-auto p-0" align="end" data-testid={`${testid}-calendar`}>
          <Calendar mode="single" locale={ptBR} selected={toDate(value)} defaultMonth={toDate(value) || toDate(min) || (max ? new Date(new Date().getFullYear() - 30, 0, 1) : undefined)} disabled={disabled}
            captionLayout="dropdown-buttons" fromYear={min ? Number(min.slice(0, 4)) : 1920} toYear={max ? Number(max.slice(0, 4)) : new Date().getFullYear() + 30}
            classNames={{ caption_label: "hidden", caption_dropdowns: "flex gap-1", dropdown: "rounded-md border bg-background px-1 py-0.5 text-sm", vhidden: "hidden" }}
            onSelect={(d) => { if (d) { onChange(isoOf(d)); setTxt(null); setOpen(false); } }} initialFocus />
        </PopoverContent>
      </Popover>
    </div>
  );
};

export const DateField = ({ label, className, ...rest }) => (
  <div className={`space-y-1.5 ${className || ""}`}>
    <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{label}</label>
    <DateInput {...rest} />
  </div>
);
