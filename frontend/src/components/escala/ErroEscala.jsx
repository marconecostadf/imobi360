import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { AlertTriangle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const subs = new Set();

// Erro da escala: estruturado (problemas / código) abre o quadro com o que aconteceu, onde e como resolver; os demais viram aviso simples.
export function erroEscala(e) {
  const d = e?.response?.data?.detail;
  if (d && typeof d === "object" && (d.problemas || d.codigo)) subs.forEach((f) => f(d));
  else if (!e?.response) toast.error("Sem conexão com o servidor. Confira a internet e tente de novo – nada do que está na tela foi perdido.");
  else toast.error(errMsg(e));
}

export function ErroEscalaDialog() {
  const [d, setD] = useState(null);
  const [tec, setTec] = useState(false);
  const { user } = useAuth();
  const nav = useNavigate();
  useEffect(() => { const f = (x) => { setTec(false); setD(x); }; subs.add(f); return () => subs.delete(f); }, []);
  if (!d) return null;
  const admin = user?.role === "ADMIN";
  return (
    <Dialog open onOpenChange={() => setD(null)}>
      <DialogContent className="max-h-[90vh] max-w-xl overflow-y-auto" data-testid="erro-escala-dialog">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><AlertTriangle className="h-5 w-5 text-amber-600" />{d.code === "erro_inesperado" ? "Erro inesperado" : "Não foi possível concluir"}</DialogTitle></DialogHeader>
        <p className="text-sm font-semibold" data-testid="erro-escala-mensagem">{d.message}</p>
        {(d.problemas || []).map((p, i) => (
          <div key={i} className="space-y-1 rounded-lg border-l-4 border-amber-500 bg-amber-50 p-3 text-sm" data-testid={`erro-escala-problema-${i}`}>
            <p className="font-semibold">{p.o_que}</p>
            {p.onde && <p className="text-xs"><b>Onde:</b> {p.onde}</p>}
            {p.como && <p className="text-xs"><b>Como resolver:</b> {p.como}</p>}
            {p.link && <Button size="sm" variant="outline" onClick={() => { setD(null); nav(p.link); }} data-testid={`erro-escala-abrir-${i}`}>{p.link_label || "Abrir"}</Button>}
          </div>
        ))}
        {admin && d.code === "erro_inesperado" && <div className="text-xs">
          <button type="button" className="text-muted-foreground underline" onClick={() => setTec(!tec)} data-testid="erro-escala-tecnico-toggle">{tec ? "Ocultar" : "Ver"} detalhes técnicos</button>
          {tec && <pre className="mt-1 whitespace-pre-wrap rounded bg-muted p-2" data-testid="erro-escala-tecnico">{`Código: ${d.codigo}\nData/hora: ${new Date(d.em).toLocaleString("pt-BR")}${d.tecnico ? `\nMensagem técnica: ${d.tecnico}` : ""}`}</pre>}
        </div>}
        {(!admin || d.code !== "erro_inesperado") && d.codigo && <p className="text-xs text-muted-foreground" data-testid="erro-escala-codigo">Código: {d.codigo}</p>}
        <Button onClick={() => setD(null)} data-testid="erro-escala-fechar">Entendi</Button>
      </DialogContent>
    </Dialog>
  );
}

const ACOES = ["", "abrir", "gerar", "completar vagas", "salvar", "validar", "publicar", "editar publicada", "excluir", "duplicar"];

export function LogErrosEscala() {
  const [f, setF] = useState({ local: "", inicio: "", fim: "", acao: "" });
  const [xs, setXs] = useState([]);
  const [aberto, setAberto] = useState(null);
  const [erro, setErro] = useState("");
  useEffect(() => { api.get("/escala/erros", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then((r) => { setErro(""); setXs(r.data); }).catch((e) => { setXs([]); setErro(errMsg(e)); }); }, [f]); // eslint-disable-line react-hooks/exhaustive-deps
  const s = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="space-y-3" data-testid="log-erros-escala">
      <div className="flex flex-wrap gap-2 text-sm">
        <input className="rounded border px-2 py-1" placeholder="Local" value={f.local} onChange={s("local")} data-testid="log-erros-local" />
        <DateField label="De" value={f.inicio} onChange={(v) => setF({ ...f, inicio: v })} testid="log-erros-inicio" />
        <DateField label="Até" value={f.fim} onChange={(v) => setF({ ...f, fim: v })} testid="log-erros-fim" />
        <select className="rounded border px-2 py-1" value={f.acao} onChange={s("acao")} data-testid="log-erros-acao">{ACOES.map((a) => <option key={a} value={a}>{a || "Todas as ações"}</option>)}</select>
      </div>
      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full text-xs"><thead><tr className="bg-muted text-left"><th className="p-2">Data/hora</th><th className="p-2">Usuário</th><th className="p-2">Local</th><th className="p-2">Ação</th><th className="p-2">Tipo</th><th className="p-2">Mensagem exibida</th><th className="p-2">Código</th><th className="p-2">Detalhe técnico</th></tr></thead>
          <tbody>{xs.map((x) => (
            <tr key={x.id} className="border-t align-top" data-testid={`log-erro-${x.codigo}`}>
              <td className="p-2 whitespace-nowrap">{new Date(x.em).toLocaleString("pt-BR")}</td><td className="p-2">{x.usuario}</td><td className="p-2">{x.local}</td><td className="p-2">{x.acao}</td><td className="p-2">{x.tipo === "validacao" ? "Problema de dados" : "Inesperado"}</td>
              <td className="p-2">{x.mensagem}</td><td className="p-2 font-mono">{x.codigo}</td>
              <td className="p-2"><span className="font-mono">{x.tecnico}</span>{x.detalhe && <button type="button" className="ml-1 underline" onClick={() => setAberto(aberto === x.id ? null : x.id)} data-testid={`log-erro-detalhe-${x.codigo}`}>{aberto === x.id ? "ocultar" : "rastreamento"}</button>}
                {aberto === x.id && <pre className="mt-1 max-h-64 max-w-xl overflow-auto whitespace-pre-wrap rounded bg-muted p-2">{x.detalhe}</pre>}</td>
            </tr>))}</tbody></table>
        {erro ? <p className="p-4 text-sm text-red-700" data-testid="log-erros-falha">{erro}</p> : !xs.length && <p className="p-4 text-sm text-muted-foreground" data-testid="log-erros-vazio">Nenhum erro registrado.</p>}
      </div>
    </div>
  );
}
