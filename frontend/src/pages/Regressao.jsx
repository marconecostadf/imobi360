import { useEffect, useState } from "react";
import { toast } from "sonner";
import { CheckCircle2, XCircle, Play, History } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { PageHead, Card, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";

const ORIGEM = { manual: "Botão (manual)", publicacao: "Antes da publicação de versão" };

function Resultado({ r }) {
  return (
    <div className="space-y-4" data-testid="regressao-resultado">
      <p className={`rounded-xl p-3 text-sm font-semibold ${r.ok ? "bg-emerald-50 text-emerald-900" : "bg-red-50 text-red-900"}`} data-testid="regressao-resumo">
        {r.ok ? "TODOS OS TESTES PASSARAM" : `${r.falhas} TESTE(S) FALHARAM`} · {r.total} testes · {fmtDateTime(r.data)} · versão {r.versao || "-"} · {ORIGEM[r.origem] || r.origem} · {r.por}{r.segundos != null ? ` · ${r.segundos}s` : ""}
      </p>
      {r.grupos.map((g, gi) => (
        <Card key={g.grupo} className="p-4" data-testid={`regressao-grupo-${gi}`}>
          <p className="mb-2 font-display font-semibold">{g.grupo} <span className="text-xs text-muted-foreground">({g.testes.filter((t) => t.ok).length}/{g.testes.length} passaram)</span></p>
          <ul className="space-y-1 text-sm">
            {g.testes.map((t, i) => (
              <li key={i} className="flex items-start gap-2" data-testid={`regressao-teste-${gi}-${i}`}>
                {t.ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />}
                <span><b className={t.ok ? "" : "text-red-800"}>{t.ok ? "PASSOU" : "FALHOU"}</b> · {t.nome.trim()}{!t.ok && <span className="block break-all text-xs text-red-700">Motivo: {t.motivo}</span>}</span>
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  );
}

export default function Regressao() {
  const [hist, setHist] = useState([]);
  const [sel, setSel] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get("/regressao/execucoes").then((r) => setHist(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const rodar = async () => {
    setBusy(true);
    try { const { data } = await api.post("/regressao/rodar"); setSel(data); toast[data.ok ? "success" : "error"](data.ok ? `Todos os ${data.total} testes passaram` : `${data.falhas} teste(s) falharam`); load(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const abrir = (id) => api.get(`/regressao/execucoes/${id}`).then((r) => setSel(r.data)).catch((e) => toast.error(errMsg(e)));
  return (
    <div data-testid="regressao-page">
      <PageHead title="Testes de regressão" sub="Conjunto fixo de testes automáticos da roleta e da escala. Rodam num banco isolado, com dados próprios de TESTE: não usam nem alteram dados reais e não enviam avisos. Também rodam sozinhos antes de cada publicação de versão (se algum falhar, a publicação é bloqueada).">
        <Button onClick={rodar} disabled={busy} className="rounded-full" data-testid="regressao-rodar-btn"><Play className="mr-1 h-4 w-4" />{busy ? "Rodando…" : "RODAR TESTES DE REGRESSÃO"}</Button>
      </PageHead>
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div>{sel ? <Resultado r={sel} /> : <Empty>Clique em "Rodar testes de regressão" ou escolha uma execução do histórico.</Empty>}</div>
        <Card className="h-fit p-4" data-testid="regressao-historico">
          <p className="mb-2 flex items-center gap-1 font-display font-semibold"><History className="h-4 w-4" />Histórico</p>
          {!hist.length && <p className="text-sm text-muted-foreground">Nenhuma execução ainda.</p>}
          <div className="space-y-1">{hist.map((h) => (
            <button key={h.id} type="button" onClick={() => abrir(h.id)} className={`block w-full rounded-lg border px-2 py-1.5 text-left text-xs hover:bg-secondary ${sel?.id === h.id ? "ring-2 ring-primary" : ""}`} data-testid={`regressao-hist-${h.id}`}>
              <span className={`font-bold ${h.ok ? "text-emerald-700" : "text-red-700"}`}>{h.ok ? "PASSOU" : `FALHOU (${h.falhas})`}</span> · {fmtDateTime(h.data)} · v{h.versao || "-"}<span className="block text-muted-foreground">{ORIGEM[h.origem] || h.origem} · {h.por} · {h.total} testes</span>
            </button>
          ))}</div>
        </Card>
      </div>
    </div>
  );
}
