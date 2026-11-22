import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, BASE, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Logo } from "@/components/Marca";

export default function PublicChave() {
  const { tok } = useParams();
  const [d, setD] = useState(null);
  const [erro, setErro] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/public/chaves/${tok}`).then((r) => setD(r.data)).catch((e) => setErro(errMsg(e))); }, [tok]);
  const confirmar = async () => { setBusy(true); try { const { data } = await api.post(`/public/chaves/${tok}/confirmar`); setD({ ...d, ...data }); } catch (e) { setErro(errMsg(e)); } finally { setBusy(false); } };
  const br = (s) => new Date(s).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  return (
    <div className="flex min-h-screen items-start justify-center bg-secondary/40 p-4" data-testid="public-chave">
      <div className="w-full max-w-md space-y-4 rounded-2xl bg-card p-6 shadow">
        <Logo className="h-12" fallback={d ? <p className="font-display text-lg font-bold">{d.imobiliaria}</p> : null} />
        {erro && <p className="text-sm text-red-700" data-testid="public-chave-erro">{erro}</p>}
        {d && <>
          <h1 className="font-display text-xl font-bold">Retirada de chaves</h1>
          <p className="text-sm"><b>{d.retirante}</b>, confira a retirada na {d.imobiliaria}:</p>
          <ul className="space-y-1 text-sm" data-testid="public-chave-dados"><li>Imóvel: <b>{d.imovel}</b></li><li>Itens: {d.itens}</li><li>Retirada: {br(d.retirada_em)}</li><li>Devolver até: <b>{br(d.prazo)}</b></li></ul>
          {d.situacao === "aguardando" ? <>
            <img src={`${BASE}/api/public/chaves/${tok}/selfie`} alt="selfie" className="h-24 w-24 rounded-full object-cover" data-testid="public-chave-selfie" />
            <Button className="w-full" onClick={confirmar} disabled={busy} data-testid="public-chave-confirmar">CONFIRMO A RETIRADA</Button>
          </> : <p className="rounded bg-emerald-100 p-3 text-sm font-semibold text-emerald-900" data-testid="public-chave-situacao">{d.situacao_rotulo}{d.confirmada_em ? ` em ${br(d.confirmada_em)}` : ""}</p>}
        </>}
      </div>
    </div>
  );
}
