import { useEffect, useState } from "react";
import { toast } from "sonner";
import { FlaskConical, Trash2, Search } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { PageHead, Card, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

export const TesteTag = ({ r, id }) => (r?.teste ? <span className="ml-1 rounded bg-fuchsia-600 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white" data-testid={`tag-teste-${id || r.id}`}>TESTE</span> : null);

function Flag({ k, label, testid }) {
  const [v, setV] = useState(localStorage.getItem(k) === "1");
  return <label className="flex items-center gap-2 text-sm"><Switch checked={v} onCheckedChange={(x) => { setV(x); localStorage.setItem(k, x ? "1" : "0"); toast.success("Aplicado nesta sessão (recarregue as telas abertas)"); }} data-testid={testid} />{label}</label>;
}

function Lista({ grupos, acao, rotulo, testid }) {
  if (!grupos.length) return <Empty>Nenhum registro.</Empty>;
  return grupos.map((g) => (
    <Card key={g.colecao} className="p-4" data-testid={`${testid}-${g.colecao}`}>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><p className="font-display font-semibold">{g.colecao} <span className="text-xs text-muted-foreground">({g.total})</span></p>
        <Button size="sm" variant="outline" onClick={() => acao(g.colecao, g.itens.map((i) => i.id), `todos os ${g.total} de ${g.colecao}`)} data-testid={`${testid}-${g.colecao}-todos`}>{rotulo} todos</Button></div>
      <ul className="max-h-64 space-y-1 overflow-auto text-sm">{g.itens.map((i) => (
        <li key={i.id} className="flex items-center justify-between gap-2 border-b py-1" data-testid={`${testid}-item-${i.id}`}>
          <span className="min-w-0 truncate">{i.rotulo}{i.email && i.email !== i.rotulo ? <span className="text-xs text-muted-foreground"> · {i.email}</span> : null}<span className="text-xs text-muted-foreground"> · {fmtDateTime(i.created_at)}</span></span>
          <Button size="sm" variant="ghost" onClick={() => acao(g.colecao, [i.id], i.rotulo)} data-testid={`${testid}-acao-${i.id}`}>{rotulo}</Button>
        </li>))}</ul>
    </Card>
  ));
}

export default function DadosTeste() {
  const [d, setD] = useState(null);
  const [lev, setLev] = useState(null);
  const [conf, setConf] = useState(null);
  const load = () => api.get("/dados-teste").then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const levantar = () => api.get("/dados-teste/levantamento").then((r) => setLev(r.data)).catch((e) => toast.error(errMsg(e)));
  const marcar = (teste) => (colecao, ids, nome) => setConf({ titulo: teste ? "Marcar como TESTE" : "Desmarcar TESTE", texto: `${teste ? "Marcar" : "Desmarcar"} ${nome}? ${teste ? "Registros marcados saem de listas, relatórios, métricas, painéis e notificações reais, e poderão ser apagados." : "Volta a ser tratado como dado real."}`,
    ok: async () => { await api.post("/dados-teste/marcar", { colecao, ids, teste, confirmar: true }); toast.success("Feito"); load(); if (lev) levantar(); } });
  const apagar = async (colecoes) => {
    try {
      const { data } = await api.post("/dados-teste/apagar", { colecoes, confirmar: false });
      if (!data.total) return toast.info("Nada marcado como TESTE para apagar");
      setConf({ titulo: "Apagar dados de TESTE", previa: data.previa, texto: `Serão apagados ${data.total} registro(s) marcados como TESTE (somente marcados). Esta ação não pode ser desfeita.`,
        ok: async () => { const r = await api.post("/dados-teste/apagar", { colecoes, confirmar: true }); toast.success(`${r.data.total} registro(s) de TESTE apagados`); load(); } });
    } catch (e) { toast.error(errMsg(e)); }
  };
  if (!d) return null;
  return (
    <div data-testid="dados-teste-page">
      <PageHead title="Dados de teste" sub="Registros com a marca TESTE ficam fora de listas, relatórios, métricas, painéis e notificações reais. Só registros marcados podem ser apagados aqui.">
        <Button variant="destructive" onClick={() => apagar(null)} className="rounded-full" data-testid="dados-teste-apagar-todos"><Trash2 className="mr-1 h-4 w-4" />APAGAR TODOS OS DADOS DE TESTE</Button>
      </PageHead>
      <Card className="mb-6 space-y-2 p-4">
        <Flag k="ver_teste" label="Mostrar os dados de TESTE nas telas (com a etiqueta TESTE) – só para você" testid="dados-teste-ver" />
        <Flag k="modo_teste" label="Modo teste nesta sessão: tudo o que eu cadastrar nasce marcado como TESTE e não avisa usuários reais" testid="dados-teste-modo" />
      </Card>
      <h2 className="mb-2 flex items-center gap-1 font-display text-lg font-semibold"><FlaskConical className="h-5 w-5" />Marcados como TESTE ({d.total})</h2>
      <div className="mb-8 space-y-3">
        <Lista grupos={d.colecoes} acao={marcar(false)} rotulo="Desmarcar" testid="dados-teste-marcados" />
        {d.colecoes.map((g) => <Button key={g.colecao} size="sm" variant="outline" className="mr-2" onClick={() => apagar([g.colecao])} data-testid={`dados-teste-apagar-${g.colecao}`}>Apagar TESTE de {g.colecao}</Button>)}
      </div>
      <h2 className="mb-2 flex items-center gap-1 font-display text-lg font-semibold"><Search className="h-5 w-5" />Levantamento: registros que parecem de teste (ainda NÃO marcados)</h2>
      <p className="mb-2 text-sm text-muted-foreground">Só lista. Nada é marcado sem você confirmar item a item (ou por tipo).</p>
      <Button onClick={levantar} variant="outline" className="mb-3" data-testid="dados-teste-levantar">Fazer levantamento</Button>
      {lev && <div className="mb-8 space-y-3" data-testid="dados-teste-levantamento">{!lev.total ? <Empty>Nenhum registro com cara de teste encontrado.</Empty> : <Lista grupos={lev.colecoes} acao={marcar(true)} rotulo="Marcar TESTE" testid="dados-teste-lev" />}</div>}
      <h2 className="mb-2 font-display text-lg font-semibold">Registro do que foi marcado/apagado</h2>
      <Card className="p-4 text-sm" data-testid="dados-teste-historico">{!d.historico.length ? <p className="text-muted-foreground">Nada ainda.</p> : d.historico.map((h) => <p key={h.id} className="border-b py-1">{fmtDateTime(h.data)} · <b>{h.acao}</b> · {h.por} · {Object.entries(h.colecoes).map(([c, n]) => `${c}: ${n}`).join(", ")}</p>)}</Card>
      <Dialog open={!!conf} onOpenChange={(v) => !v && setConf(null)}>
        <DialogContent className="max-w-lg" data-testid="dados-teste-confirmar-dialog">
          <DialogHeader><DialogTitle>{conf?.titulo}</DialogTitle></DialogHeader>
          <p className="text-sm">{conf?.texto}</p>
          {conf?.previa && <ul className="max-h-60 overflow-auto text-xs">{conf.previa.map((g) => <li key={g.colecao}><b>{g.colecao}: {g.total}</b> – {g.itens.slice(0, 8).map((i) => i.rotulo).join(", ")}{g.total > 8 ? "…" : ""}</li>)}</ul>}
          <DialogFooter><Button variant="outline" onClick={() => setConf(null)} data-testid="dados-teste-cancelar">Cancelar</Button>
            <Button onClick={async () => { try { await conf.ok(); } catch (e) { toast.error(errMsg(e)); } setConf(null); }} data-testid="dados-teste-confirmar">Confirmar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
