import { useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { APP_VERSION, plataforma, ehCelular } from "@/version";
import { atualizarWeb } from "@/components/AvisoVersao";

const dBR = (s) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");

// Aba Conta: mostra a versão instalada e a mais recente; no navegador/PWA força o carregamento da versão nova.
export function AtualizarVersaoBtn({ className = "" }) {
  const [open, setOpen] = useState(false);
  const [v, setV] = useState(null);
  const [busy, setBusy] = useState(false);
  const abrir = () => {
    setOpen(true); setV(null);
    api.get("/app/versao", { params: { versao: APP_VERSION, plataforma: ehCelular() ? plataforma() : "desktop" } }).then((r) => setV(r.data)).catch(() => setV({}));
  };
  const ult = v?.nova || v?.atual;
  return (
    <>
      <button type="button" onClick={abrir} className={className} data-testid="nav-atualizar-versao"><RefreshCw className="h-4 w-4" /> Atualizar versão</button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent data-testid="atualizar-versao-dialog">
          <DialogHeader><DialogTitle>Atualizar versão</DialogTitle></DialogHeader>
          <p className="text-sm">Versão instalada: <b data-testid="atualizar-versao-instalada">{APP_VERSION}</b></p>
          <p className="text-sm">Mais recente: <b data-testid="atualizar-versao-recente">{!v ? "verificando…" : ult ? `${ult.numero}${ult.publicada_em ? ` – publicada em ${dBR(ult.publicada_em)}` : ""}` : APP_VERSION}</b></p>
          <p className="text-xs text-muted-foreground">{v?.nova ? "Há uma versão nova. Toque em Atualizar agora." : "Você já está na versão mais recente. Atualizar agora recarrega o sistema limpando o cache, para garantir o código publicado mais novo."}</p>
          <Button disabled={busy} onClick={() => { setBusy(true); atualizarWeb(); }} data-testid="atualizar-versao-agora"><RefreshCw className="mr-2 h-4 w-4" />{busy ? "Atualizando…" : "Atualizar agora"}</Button>
        </DialogContent>
      </Dialog>
    </>
  );
}
