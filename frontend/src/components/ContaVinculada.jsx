import { useEffect, useState } from "react";
import { Link2 } from "lucide-react";
import { api } from "@/lib/api";

// Contas vinculadas (mesmo CPF/telefone): aviso/bloqueio ao digitar e seção com a outra conta — espelhado em mobile/src/components/ContaVinculada.tsx
export function VinculoAviso({ f }) {
  const [r, setR] = useState(null);
  const cpf = (f.cpf || "").replace(/\D/g, ""), phone = (f.phone || "").replace(/\D/g, "");
  useEffect(() => {
    if (cpf.length !== 11 && phone.length < 10) return setR(null);
    const t = setTimeout(() => api.get("/users/vinculo-check", { params: { cpf, phone, email: f.email || "", role: f.role || "", uid: f.id || "" } }).then((x) => setR(x.data)).catch(() => setR(null)), 400);
    return () => clearTimeout(t);
  }, [cpf, phone, f.email, f.role, f.id]);
  if (!r?.erro && !r?.aviso) return null;
  return <p className={`rounded-md p-2 text-xs sm:col-span-2 ${r.erro ? "bg-red-50 text-red-800" : "bg-amber-50 text-amber-900"}`} data-testid={r.erro ? "vinculo-erro" : "vinculo-aviso"}>{r.erro || r.aviso}</p>;
}

export function ContaVinculada({ uid, onAbrir }) {
  const [l, setL] = useState([]);
  useEffect(() => { if (uid) api.get(`/users/${uid}/vinculadas`).then((r) => setL(r.data)).catch(() => setL([])); }, [uid]);
  if (!l.length) return null;
  return (
    <div className="rounded-lg border p-3 text-sm sm:col-span-2" data-testid="conta-vinculada">
      <p className="mb-1 flex items-center gap-1 text-xs font-bold uppercase text-muted-foreground"><Link2 className="h-3 w-3" />Conta vinculada (mesmo CPF)</p>
      {l.map((o) => (
        <p key={o.id} data-testid={`conta-vinculada-${o.id}`}>{o.name} · {o.cargo} · {o.email} · {o.pending ? "Aguardando aprovação" : o.active ? "Ativo" : "Inativo"}
          {onAbrir && <button type="button" className="ml-2 font-semibold text-primary underline" onClick={() => onAbrir(o.id)} data-testid={`conta-vinculada-abrir-${o.id}`}>Abrir</button>}</p>))}
    </div>
  );
}
