import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MessageCircle, Mail, CheckCircle2, Download, RefreshCw } from "lucide-react";
import { api, digits, waNum } from "@/lib/api";
import { PageHead, Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Logo } from "@/components/Marca";
import { atualizarWeb } from "@/components/AvisoVersao";
import { NovidadesHistorico } from "@/components/Novidades";
import { APP_VERSION, plataforma } from "@/version";

const dBR = (s) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");
export const baixar = async (v) => { const { data } = await api.post(`/app/versao/${v.id}/download`); window.open(data.link, "_blank"); };

export default function Sobre() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/sobre", { params: { plataforma: plataforma(), versao: APP_VERSION } }).then((r) => setD(r.data)).catch(() => setD({ erro: true })); }, []);
  if (!d) return null;
  if (d.erro) return <div data-testid="sobre-page"><PageHead title="Sobre" sub="Não foi possível carregar as informações agora." /><NovidadesHistorico /></div>;
  const v = d.versao;
  const e = d.empresa;
  const wa = digits(d.suporte_whatsapp);
  return (
    <div data-testid="sobre-page">
      <PageHead title="Sobre" sub="Informações do app e da imobiliária." />
      <div className="grid min-w-0 gap-4 lg:grid-cols-2 [&>*]:min-w-0 [&>*]:break-words">
        <Card className="space-y-3">
          <div className="flex items-center gap-4"><Logo className="h-14 max-w-[200px]" fallback={<span className="font-display text-xl font-bold">LUH</span>} testid="sobre-logo" /><p className="font-display text-lg font-semibold" data-testid="sobre-app">{d.app}</p></div>
          <p className="text-sm">Versão em uso: <b data-testid="sobre-versao">{APP_VERSION}</b> ({{ web: "navegador", pwa: "app instalado (PWA)", ios_pwa: "iPhone (PWA)" }[plataforma()]}){v.atual?.publicada_em && <> · publicada em <b data-testid="sobre-data">{dBR(v.atual.publicada_em)}</b></>}</p>
          {v.nova ? (
            <div className="rounded-lg bg-amber-50 p-3 text-sm" data-testid="sobre-nova">
              <p className="font-semibold">Nova versão {v.nova.numero} disponível – publicada em {dBR(v.nova.publicada_em)}</p>
              <p className="my-1 whitespace-pre-line text-muted-foreground">{v.nova.notas}</p>
              <div className="flex flex-wrap gap-2"><Button size="sm" onClick={atualizarWeb} data-testid="sobre-atualizar"><RefreshCw className="mr-1 h-4 w-4" />Atualizar agora</Button>
                <Button size="sm" variant="outline" onClick={() => baixar(v.nova)} data-testid="sobre-baixar"><Download className="mr-1 h-4 w-4" />Baixar app Android</Button></div>
            </div>
          ) : <p className="flex items-center gap-2 text-sm font-semibold text-emerald-700" data-testid="sobre-atualizado"><CheckCircle2 className="h-4 w-4" />App atualizado</p>}
          {v.atual?.notas && <div><p className="text-xs font-semibold uppercase text-muted-foreground">Notas desta versão</p><p className="whitespace-pre-line text-sm" data-testid="sobre-notas">{v.atual.notas}</p></div>}
          <p className="text-sm">Plataforma: <b data-testid="sobre-plataforma">Web/PWA</b></p>
          <p className="text-sm">Usuário: <b>{d.usuario.nome}</b> · {d.usuario.perfil}</p>
        </Card>
        <Card className="space-y-2 text-sm" data-testid="sobre-empresa">
          <p className="font-semibold">{e.razao_social || e.nome}</p>
          {e.cnpj && <p>CNPJ {e.cnpj}</p>}{e.creci && <p>CRECI {e.creci}</p>}{e.endereco && <p>{e.endereco}</p>}
          <p className="pt-2 font-semibold">Suporte</p>
          <div className="flex flex-wrap gap-2">
            {wa && <a href={`https://wa.me/${waNum(wa)}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-full bg-[#1fa855] px-3 py-1 text-white" data-testid="sobre-whatsapp"><MessageCircle className="h-4 w-4" />WhatsApp</a>}
            {d.suporte_email && <a href={`mailto:${d.suporte_email}`} className="inline-flex items-center gap-1 rounded-full border px-3 py-1" data-testid="sobre-email"><Mail className="h-4 w-4" />{d.suporte_email}</a>}
            {!wa && !d.suporte_email && <span className="text-muted-foreground">Contato de suporte não configurado.</span>}
          </div>
          <div className="flex gap-4 pt-2">
            <Link to="/termos" className="text-primary underline" data-testid="sobre-termos">Termos de Uso</Link>
            <Link to="/privacidade" className="text-primary underline" data-testid="sobre-privacidade">Política de Privacidade (LGPD)</Link>
          </div>
        </Card>
      </div>
      <NovidadesHistorico />
    </div>
  );
}
