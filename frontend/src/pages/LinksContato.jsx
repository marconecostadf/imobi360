import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Copy, Download, Pencil, Trash2 } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { PageHead, Card, Empty, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const B = process.env.REACT_APP_BACKEND_URL;
const V = { nome: "", produto_id: "", mensagem: "", titulo: "", ativo: true };

function Editor({ link, prods, onClose }) {
  const [f, setF] = useState(link ? { nome: link.nome, produto_id: link.produto_id || "", mensagem: link.mensagem, titulo: link.titulo || "", ativo: link.ativo } : V);
  const [img, setImg] = useState(null);
  const salvar = async () => {
    try {
      const { data } = link ? await api.put(`/captacao/links/${link.id}`, f).then(() => ({ data: link })) : await api.post("/captacao/links", f);
      if (img) { const fd = new FormData(); fd.append("file", img); await api.post(`/captacao/links/${data.id}/imagem`, fd); }
      toast.success("Link salvo"); onClose(true);
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={() => onClose(false)}><DialogContent className="max-w-lg" data-testid="link-editor">
      <DialogHeader><DialogTitle>{link ? "Editar link de contato" : "Novo link de contato"}</DialogTitle></DialogHeader>
      <label className="text-xs font-semibold">Nome da campanha<Input value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} data-testid="link-nome" /></label>
      <NativeSelect label="Produto/interesse (vazio → Triagem SDR)" value={f.produto_id} onChange={(v) => setF({ ...f, produto_id: v })} placeholder="Sem produto (Triagem)" options={prods.map((p) => ({ value: p.id, label: p.nome }))} testid="link-produto" />
      <label className="text-xs font-semibold">Mensagem que vai pronta no WhatsApp<Input value={f.mensagem} placeholder="Olá! Quero saber mais sobre o …" onChange={(e) => setF({ ...f, mensagem: e.target.value })} data-testid="link-mensagem" /></label>
      <label className="text-xs font-semibold">Título da página (opcional)<Input value={f.titulo} onChange={(e) => setF({ ...f, titulo: e.target.value })} data-testid="link-titulo" /></label>
      <label className="text-xs font-semibold">Imagem (opcional)<Input type="file" accept="image/*" onChange={(e) => setImg(e.target.files?.[0] || null)} data-testid="link-imagem" /></label>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.ativo} onChange={(e) => setF({ ...f, ativo: e.target.checked })} data-testid="link-ativo" />Ativo</label>
      <Button onClick={salvar} disabled={!f.nome.trim()} data-testid="link-salvar">Salvar</Button>
    </DialogContent></Dialog>);
}

export default function LinksContato() {
  const [ls, setLs] = useState(null);
  const [prods, setProds] = useState([]);
  const [ed, setEd] = useState(null);
  const load = () => api.get("/captacao/links").then((r) => setLs(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); api.get("/produtos").then((r) => setProds(r.data)); }, []);
  const excluir = async (l) => { if (!window.confirm(`Excluir o link "${l.nome}"? Quem usar o link antigo verá "indisponível".`)) return; await api.delete(`/captacao/links/${l.id}`); load(); };
  if (!ls) return null;
  return (
    <div data-testid="links-contato-page">
      <PageHead title="Links de contato (WhatsApp)" sub="Página que pede nome e WhatsApp, cria o lead e abre a conversa com o corretor sorteado. Use na bio do Instagram, anúncios, site e com o QR code em placas e panfletos.">
        <Button onClick={() => setEd({})} data-testid="link-novo">Novo link</Button>
      </PageHead>
      {!ls.length ? <Empty>Nenhum link criado.</Empty> : (
        <div className="grid gap-3 md:grid-cols-2">{ls.map((l) => (
          <Card key={l.id} className="flex gap-3 p-4" data-testid={`link-${l.id}`}>
            <img src={`${B}/api/public/contato/${l.slug}/qr.png`} alt="QR code" className="h-28 w-28 shrink-0 rounded border" data-testid={`link-qr-${l.id}`} />
            <div className="min-w-0 flex-1 space-y-1 text-sm">
              <p className="font-semibold">{l.nome}{!l.ativo && <span className="ml-2 rounded bg-stone-200 px-1.5 text-[11px]">inativo</span>}</p>
              <p className="text-xs text-muted-foreground">{l.produto_nome || "Sem produto → Triagem SDR"} · "{l.mensagem}"</p>
              <p className="text-xs" data-testid={`link-contadores-${l.id}`}>Acessos: <b>{l.acessos}</b> · Leads: <b>{l.leads}</b>{l.acessos ? ` (${Math.round((l.leads / l.acessos) * 100)}%)` : ""}</p>
              <p className="truncate text-xs text-primary">{l.url}</p>
              <div className="flex flex-wrap gap-1 pt-1">
                <Button size="sm" variant="outline" onClick={() => { navigator.clipboard.writeText(l.url); toast.success("Link copiado"); }} data-testid={`link-copiar-${l.id}`}><Copy className="mr-1 h-3.5 w-3.5" />Copiar link</Button>
                <Button size="sm" variant="outline" asChild><a href={`${B}/api/public/contato/${l.slug}/qr.png`} download={`qr-${l.nome}.png`} data-testid={`link-baixar-qr-${l.id}`}><Download className="mr-1 h-3.5 w-3.5" />QR code</a></Button>
                <Button size="sm" variant="ghost" onClick={() => setEd(l)} aria-label="Editar" data-testid={`link-editar-${l.id}`}><Pencil className="h-3.5 w-3.5" /></Button>
                <Button size="sm" variant="ghost" onClick={() => excluir(l)} aria-label="Excluir" data-testid={`link-excluir-${l.id}`}><Trash2 className="h-3.5 w-3.5 text-red-600" /></Button>
              </div>
            </div>
          </Card>))}</div>)}
      {ed && <Editor link={ed.id ? ed : null} prods={prods} onClose={(ok) => { setEd(null); if (ok) load(); }} />}
    </div>);
}
