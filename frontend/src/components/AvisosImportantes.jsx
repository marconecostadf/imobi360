import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Info } from "lucide-react";
import { api } from "@/lib/api";
import { APP_VERSION, plataforma } from "@/version";

export function AvisosImportantes() {
  const [it, setIt] = useState([]);
  useEffect(() => {
    const load = () => api.get("/avisos-importantes", { params: { versao: APP_VERSION, plataforma: plataforma() } }).then((r) => setIt(r.data)).catch(() => {});
    load();
    const t = setInterval(load, 60000);
    return () => clearInterval(t);
  }, []);
  if (!it.length) return null;
  return (
    <div className="mb-6 rounded-2xl border border-amber-200 bg-amber-50/70 p-4" data-testid="avisos-importantes">
      <p className="mb-2 font-display font-semibold text-amber-900">Avisos importantes</p>
      <div className="grid gap-2 md:grid-cols-2">
        {it.map((a) => (
          <Link key={a.id} to={a.link} className="flex items-start gap-2 rounded-lg bg-white px-3 py-2 text-sm hover:shadow-sm" data-testid={`aviso-${a.id}`}>
            {a.nivel === "info" ? <Info className="mt-0.5 h-4 w-4 text-sky-600" /> : <AlertTriangle className={`mt-0.5 h-4 w-4 ${a.nivel === "critico" ? "text-red-600" : "text-amber-600"}`} />}
            <span><b>{a.titulo}</b><br /><span className="text-xs text-muted-foreground">{a.texto}</span></span>
          </Link>
        ))}
      </div>
    </div>
  );
}
