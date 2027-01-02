// Alterar andamento do lead: quem registrou, até 24 horas; a gerência, a qualquer momento (o servidor diz em `pode_alterar`).
// Serve para observações, contatos do kanban, objeções e registros da cadência.
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Pencil, Undo2 } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { NativeSelect } from "@/components/Kit";
import { NotaField } from "@/components/NotaField";
import { CanalResultado } from "@/components/FuCanal";
import { RespostaDialog } from "@/components/CadenciaLead";

const TITULO = { observacao: "Alterar observação", contato: "Alterar contato", objecao: "Alterar objeção", cadencia: "Alterar registro da cadência" };

export const Alterado = ({ em }) => (em ? <span className="text-[11px] italic text-muted-foreground"> · alterado em {fmtDateTime(em)}</span> : null);

export function AlterarAndamentoBtn({ lid, tipo, reg, onDone }) {
  const [f, setF] = useState(null);
  const [obj, setObj] = useState(null);
  const [cad, setCad] = useState(null);
  const [busy, setBusy] = useState(false);
  const [escolher, setEscolher] = useState(false);
  if (!reg.pode_alterar) return null;
  const erro = (e) => toast.error(errMsg(e));
  const abrir = async () => {
    try {
      if (tipo === "objecao") {
        const l = (await api.get(`/crm/leads/${lid}/objecoes`)).data.objecoes;
        const o = l.findIndex((x) => x.nome === reg.objecao);
        const le = o < 0 ? -1 : l[o].leituras.findIndex((x) => x.motivo === reg.leitura);
        setObj(l);
        return setF({ objecao: o < 0 ? "" : String(o), leitura: le < 0 ? "" : String(le) });
      }
      if (tipo === "cadencia" && reg.acao === "respondeu") setCad((await api.get(`/crm/leads/${lid}/cadencia`)).data);
      setF({ texto: reg.texto || "", canal: reg.canal || "", resultado: reg.resultado || "" });
    } catch (e) { erro(e); }
  };
  const enviar = async (body, ok = "Andamento alterado") => {
    setBusy(true);
    try {
      const { data } = await api.put(`/crm/leads/${lid}/andamentos/${tipo}/${reg.id}`, body);
      toast.success(data.so_texto ? "Registro corrigido. A cadência segue onde está." : ok);
      setF(null); onDone?.();
      return true;
    } catch (e) { erro(e); return false; } finally { setBusy(false); }
  };
  const desfazer = () => enviar({ desfazer: true }, "Registro desfeito");
  const respondeu = tipo === "cadencia" && reg.acao === "respondeu";
  const podeDesfazer = tipo === "objecao" || (tipo === "cadencia" && !reg.so_texto);
  const salvar = () => enviar(tipo === "objecao" ? { objecao: Number(f.objecao), leitura: Number(f.leitura) } : f);
  const incompleto = tipo === "observacao" ? !f?.texto.trim() : tipo === "objecao" ? !f?.objecao || !f?.leitura : tipo === "contato" ? !f?.canal || !f?.resultado : false;
  return (
    <>
      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs text-primary" onClick={abrir} data-testid={`andamento-alterar-${reg.id}`}><Pencil className="mr-1 h-3 w-3" />Alterar</Button>
      <Dialog open={!!f && !escolher} onOpenChange={() => setF(null)}>
        <DialogContent className="max-h-[92vh] max-w-lg overflow-y-auto" data-testid="andamento-dialog">
          <DialogHeader><DialogTitle>{TITULO[tipo]}</DialogTitle></DialogHeader>
          <p className="-mt-2 text-sm text-muted-foreground">Registrado em {fmtDateTime(reg.em || reg.data)}. A alteração fica no histórico do lead.</p>
          {f && tipo === "observacao" && <NotaField label="Observação" value={f.texto} onChange={(v) => setF({ ...f, texto: v })} testid="andamento-texto" />}
          {f && tipo === "contato" && <>
            <CanalResultado canal={f.canal} setCanal={(v) => setF({ ...f, canal: v })} resultado={f.resultado} setResultado={(v) => setF({ ...f, resultado: v })} prefix="andamento" />
            <NotaField label="O que foi conversado" value={f.texto} onChange={(v) => setF({ ...f, texto: v })} testid="andamento-texto" />
          </>}
          {f && tipo === "objecao" && obj && <div className="grid gap-2">
            <NativeSelect label="Objeção" value={f.objecao} onChange={(v) => setF({ objecao: v, leitura: "" })} options={obj.map((o, i) => ({ value: String(i), label: o.nome }))} placeholder="Escolha…" testid="andamento-objecao" />
            <NativeSelect label="Motivo" value={f.leitura} onChange={(v) => setF({ ...f, leitura: v })} options={(obj[f.objecao]?.leituras || []).map((x, i) => ({ value: String(i), label: x.motivo }))} placeholder="Escolha…" testid="andamento-leitura" />
          </div>}
          {f && tipo === "cadencia" && <>
            <p className="rounded-lg bg-secondary/60 p-3 text-sm font-medium">{reg.descricao}</p>
            {reg.so_texto
              ? <p className="text-sm text-amber-800">A cadência já seguiu depois deste registro. A correção muda só o que está escrito aqui.</p>
              : <p className="text-sm text-muted-foreground">O lead volta para onde estava antes deste registro{["ligou", "respondeu"].includes(reg.acao) ? " e segue pelo novo" : ""}.</p>}
            {reg.acao === "ligou" && <div className="grid gap-2 sm:grid-cols-2">
              {[["atendeu", "Atendeu"], ["nao_atendeu", "Não atendeu"]].map(([v, l]) => <Button key={v} variant={reg.resultado === v ? "default" : "outline"} disabled={busy || reg.resultado === v} onClick={() => enviar({ resultado: v })} data-testid={`andamento-ligou-${v}`}>{l}{reg.resultado === v ? " (atual)" : ""}</Button>)}
            </div>}
            {respondeu && <Button variant="outline" onClick={() => setEscolher(true)} data-testid="andamento-outra-resposta">Escolher outra resposta</Button>}
          </>}
          <DialogFooter className="gap-2">
            {podeDesfazer && <Button variant="outline" className="text-red-700" disabled={busy} onClick={desfazer} data-testid="andamento-desfazer"><Undo2 className="mr-1 h-4 w-4" />Registrei por engano: desfazer</Button>}
            {tipo !== "cadencia" && <Button disabled={busy || incompleto} onClick={salvar} data-testid="andamento-salvar">Salvar</Button>}
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {respondeu && cad && <RespostaDialog open={escolher} onClose={() => setEscolher(false)} lid={lid} nome="o cliente" tel={cad.telefone} respostas={cad.respostas} emCadencia={false}
        salvar={(body) => enviar({ resposta: body.resposta, quando: body.quando, texto: body.texto })} soTexto={reg.so_texto} />}
    </>
  );
}

// Registros da cadência e objeções, com Alterar. `rev` muda quando o lead é recarregado.
export function RegistrosCadencia({ lid, rev, onDone }) {
  const [l, setL] = useState([]);
  const load = () => api.get(`/crm/leads/${lid}/andamentos`).then((r) => setL(r.data)).catch(() => {});
  useEffect(() => { load(); }, [lid, rev]); // eslint-disable-line
  if (!l.length) return null;
  return (
    <section data-testid="andamento-lista">
      <h4 className="mb-2 font-display font-semibold">Registros da cadência</h4>
      <div className="max-h-80 divide-y overflow-auto rounded-lg border">
        {l.map((x) => (
          <div key={x.id} className="flex items-center justify-between gap-2 px-3 py-2 text-sm" data-testid={`andamento-${x.id}`}>
            <div className={x.desfeito_em ? "text-muted-foreground" : ""}>
              <p className={x.desfeito_em ? "line-through" : ""}>{x.descricao}</p>
              <p className="text-[11px] text-muted-foreground">{fmtDateTime(x.em)} · {x.por}{x.rotulo ? ` · ${x.rotulo}` : ""}{x.desfeito_em ? ` · desfeito em ${fmtDateTime(x.desfeito_em)}` : <Alterado em={x.alterado_em} />}</p>
            </div>
            <AlterarAndamentoBtn lid={lid} tipo={x.tipo} reg={x} onDone={() => { load(); onDone?.(); }} />
          </div>
        ))}
      </div>
    </section>
  );
}
