import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Bold, Italic, Underline, AlignJustify, List, ListOrdered, Eye, Save, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/Kit";
import { api, errMsg, fmtDateTime } from "@/lib/api";

// Modelos editáveis (Pré-contrato Botânico – Verso e Contrato de Corretagem). Campos automáticos = blocos não editáveis.
const paraEditor = (html, campos) => html.replace(/\[\[([a-z_/]+)\]\]/g, (_, k) => `<span contenteditable="false" data-campo="${k}" class="campo-chip">[${campos[k] || k}]</span>`);

function Editor({ html, campos, onChange, testid }) {
  const ref = useRef(null);
  useEffect(() => { if (ref.current) ref.current.innerHTML = paraEditor(html, campos); }, [html]); // eslint-disable-line
  const cmd = (c, v) => { ref.current.focus(); document.execCommand(c, false, v); onChange(ref.current.innerHTML); };
  const B = ({ c, icon: I, t }) => <Button type="button" size="sm" variant="outline" title={t} onMouseDown={(e) => { e.preventDefault(); cmd(c); }} data-testid={`${testid}-${c}`}><I className="h-4 w-4" /></Button>;
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-1">
        <B c="bold" icon={Bold} t="Negrito" /><B c="italic" icon={Italic} t="Itálico" /><B c="underline" icon={Underline} t="Sublinhado" />
        <B c="justifyFull" icon={AlignJustify} t="Justificado" /><B c="insertUnorderedList" icon={List} t="Lista" /><B c="insertOrderedList" icon={ListOrdered} t="Lista numerada" />
        <select className="h-9 rounded-md border px-2 text-sm" value="" onChange={(e) => { if (e.target.value) cmd("insertHTML", paraEditor(`[[${e.target.value}]]`, campos) + "&nbsp;"); }} data-testid={`${testid}-campo`}>
          <option value="">+ Inserir campo automático</option>
          {Object.entries(campos).map(([k, l]) => <option key={k} value={k}>[{l}]</option>)}
        </select>
      </div>
      <div ref={ref} contentEditable suppressContentEditableWarning onInput={() => onChange(ref.current.innerHTML)}
        className="modelo-editor min-h-[220px] rounded-lg border bg-white p-4 text-sm leading-relaxed text-justify" data-testid={testid} />
    </div>
  );
}

function Modelo({ m, campos, reload }) {
  const [sec, setSec] = useState(m.secoes);
  const [base, setBase] = useState(m.secoes);
  useEffect(() => { setSec(m.secoes); setBase(m.secoes); }, [m.versao]); // eslint-disable-line
  const salvar = async () => { try { const r = await api.put(`/modelos-doc/${m.id}`, { secoes: sec }); toast.success(`Modelo salvo (versão ${r.data.versao})`); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const ver = async () => { try { const r = await api.post(`/modelos-doc/${m.id}/preview`, { secoes: sec }, { responseType: "blob" }); window.open(URL.createObjectURL(r.data), "_blank"); } catch (e) { toast.error(errMsg(e)); } };
  const restaurar = async (v) => { if (!window.confirm(`Restaurar a versão ${v}? O texto atual fica guardado no histórico.`)) return; try { await api.post(`/modelos-doc/${m.id}/restaurar/${v}`); toast.success("Versão restaurada"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-4" data-testid={`modelo-${m.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h3 className="font-display font-semibold">{m.nome}</h3><p className="text-xs text-muted-foreground">Versão atual: {m.versao}. Assinaturas e testemunhas são geradas automaticamente ao final.</p></div>
        <div className="flex gap-2"><Button variant="outline" onClick={ver} data-testid={`modelo-${m.id}-preview`}><Eye className="mr-1 h-4 w-4" />Pré-visualizar</Button><Button onClick={salvar} data-testid={`modelo-${m.id}-salvar`}><Save className="mr-1 h-4 w-4" />Salvar</Button></div>
      </div>
      {Object.keys(m.secoes).map((k) => (
        <div key={k}><p className="mb-1 text-sm font-semibold">{m.rotulos[k]}</p><Editor html={base[k]} campos={campos} onChange={(h) => setSec((x) => ({ ...x, [k]: h }))} testid={`modelo-${m.id}-${k}`} /></div>
      ))}
      <details data-testid={`modelo-${m.id}-historico`}><summary className="cursor-pointer text-sm font-semibold">Histórico de versões ({m.historico.length})</summary>
        <div className="mt-2 divide-y text-sm">{m.historico.map((h) => (
          <div key={h.versao} className="flex items-center justify-between py-1.5"><span>Versão {h.versao} · {h.por} · {fmtDateTime(h.em)}{h.restaurada_de ? ` (restaurada da ${h.restaurada_de})` : ""}</span>
            {h.versao !== m.versao && <Button size="sm" variant="ghost" onClick={() => restaurar(h.versao)} data-testid={`modelo-${m.id}-restaurar-${h.versao}`}><RotateCcw className="mr-1 h-3 w-3" />Restaurar</Button>}</div>
        ))}</div>
      </details>
    </Card>
  );
}

export function ModelosDoc() {
  const [d, setD] = useState(null);
  const load = () => api.get("/modelos-doc").then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  if (!d) return null;
  return <div className="space-y-6" data-testid="modelos-doc">{d.modelos.map((m) => <Modelo key={m.id} m={m} campos={d.campos} reload={load} />)}</div>;
}
