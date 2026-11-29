import { useState } from "react";
import { Printer, Download } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg, nomeArquivo } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

// Impressão direta: gera o PDF e abre a impressão do sistema (navegador/AirPrint/Android). Espelhado em mobile/src/components/Impressao.tsx
const MOBILE = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);

async function baixar(path, body) {
  return body ? api.post(path, body, { responseType: "blob" }) : api.get(path, { responseType: "blob" });
}

// janela: no celular, abrir ANTES de gerar o PDF (senão o navegador bloqueia como pop-up)
export const janelaCelular = () => (MOBILE ? window.open("", "_blank") : null);
export function imprimirBlob(blob, janela) {
  const url = URL.createObjectURL(new Blob([blob], { type: "application/pdf" }));
  if (MOBILE) { if (janela) janela.location.href = url; else window.open(url, "_blank"); return; } // celular: o visualizador de PDF do sistema tem "Imprimir"
  const ifr = document.createElement("iframe");
  ifr.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
  ifr.src = url;
  ifr.onload = () => { try { ifr.contentWindow.focus(); ifr.contentWindow.print(); } catch { window.open(url, "_blank"); } };
  document.body.appendChild(ifr);
  setTimeout(() => ifr.remove(), 120000);
}

export const AJUDA = [
  ["Celular Android", ["Abra Configurações → Dispositivos conectados → Preferências de conexão → Impressão.", "Ative o \"Serviço de impressão padrão\" ou instale o \"Mopria Print Service\" (ou o plugin da marca: HP, Epson, Canon, Brother) pela Play Store.", "O celular precisa estar no MESMO Wi-Fi do roteador onde a impressora está ligada — vale também para impressora ligada ao roteador por CABO.", "Se a impressora não aparecer: no serviço de impressão, toque em \"Adicionar impressora\" → \"Adicionar por endereço IP\" e digite o IP da impressora (veja no painel/relatório de configuração da impressora ou no roteador)."]],
  ["iPhone / iPad", ["Use uma impressora compatível com AirPrint na mesma rede Wi-Fi (por Wi-Fi ou cabo no roteador).", "Toque em IMPRIMIR → Compartilhar → Imprimir e escolha a impressora."]],
  ["Computador", ["A impressora deve estar instalada no Windows (Configurações → Bluetooth e dispositivos → Impressoras) ou no Mac (Ajustes → Impressoras).", "Impressora de rede por cabo: \"Adicionar impressora\" → se não aparecer, \"Adicionar por endereço IP/TCP-IP\".", "Ao clicar em IMPRIMIR abre a janela de impressão do navegador; marque \"Gráficos de fundo\" para sair com as cores."]],
];

export function AjudaImpressao() {
  return (
    <div className="space-y-3 text-sm" data-testid="ajuda-impressao">
      {AJUDA.map(([t, itens]) => (
        <div key={t}><p className="font-semibold">{t}</p><ul className="list-disc space-y-0.5 pl-5 text-muted-foreground">{itens.map((x) => <li key={x}>{x}</li>)}</ul></div>
      ))}
    </div>
  );
}

export const msgErro = async (e) => (e.response?.data instanceof Blob ? (JSON.parse(await e.response.data.text()).detail || "Não foi possível gerar o PDF") : errMsg(e));

export function ImprimirBtn({ path, body, testid, label = "IMPRIMIR", disabled, size, variant = "outline", nomePdf = "documento.pdf", onDone }) {
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState(false);
  const [ajuda, setAjuda] = useState(false);
  const go = async () => {
    setBusy(true);
    const w = janelaCelular();
    let r;
    try { r = await baixar(typeof path === "function" ? path() : path, typeof body === "function" ? body() : body); } catch (e) { w?.close(); toast.error(await msgErro(e)); setBusy(false); return; }
    try { imprimirBlob(r.data, w); onDone?.(); } catch { setErro(true); } finally { setBusy(false); }
  };
  const pdf = async () => {
    try {
      const r = await baixar(typeof path === "function" ? path() : path, typeof body === "function" ? body() : body);
      const a = document.createElement("a"); a.href = URL.createObjectURL(r.data); a.download = nomeArquivo(r, nomePdf); a.click();
    } catch (e) { toast.error(await msgErro(e)); }
  };
  return (
    <>
      <Button variant={variant} size={size} className="rounded-full" onClick={go} disabled={disabled || busy} data-testid={testid}><Printer className="mr-1 h-4 w-4" />{busy ? "Gerando…" : label}</Button>
      <Dialog open={erro} onOpenChange={(v) => { setErro(v); setAjuda(false); }}>
        <DialogContent data-testid={`${testid}-erro`}>
          <DialogHeader><DialogTitle>Não foi possível imprimir</DialogTitle></DialogHeader>
          <p className="text-sm">Nenhuma impressora encontrada. Verifique se o celular e a impressora estão na mesma rede Wi-Fi.</p>
          {ajuda && <AjudaImpressao />}
          <DialogFooter>
            <Button variant="outline" onClick={() => setAjuda(!ajuda)} data-testid={`${testid}-ajuda`}>Ver como ativar a impressão</Button>
            <Button onClick={pdf} data-testid={`${testid}-baixar`}><Download className="mr-1 h-4 w-4" />Baixar PDF</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
