import { useParams } from "react-router-dom";
import { Logo, useIdentidade } from "@/components/Marca";
import { usePublicMarca } from "@/components/PublicMarca";

export default function Termos({ tipo }) {
  const d = useIdentidade();
  const t = tipo === "privacidade" ? { titulo: "Política de Privacidade (LGPD)", texto: d.privacidade_texto, url: d.privacidade_url, em: d.privacidade_atualizado_em } : { titulo: "Termos de Uso", texto: d.termos_texto, url: d.termos_url, em: d.termos_atualizado_em };
  useParams();
  usePublicMarca(t.titulo);
  return (
    <div className="mx-auto max-w-3xl px-4 py-10" data-testid={`pagina-${tipo}`}>
      <Logo className="mb-6 h-12" fallback={<p className="mb-6 font-display text-2xl font-bold text-emerald-900" data-testid="termos-marca-nome">{d.nome}</p>} />
      <h1 className="mb-1 font-display text-3xl font-bold">{t.titulo}</h1>
      {t.em && <p className="mb-4 text-sm text-muted-foreground" data-testid={`${tipo}-atualizado-em`}>Última atualização: {new Date(t.em).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" })}</p>}
      {t.url && <p className="mb-4"><a href={t.url} target="_blank" rel="noreferrer" className="text-primary underline">Abrir documento completo</a></p>}
      <p className="whitespace-pre-line text-sm leading-relaxed">{t.texto || "Documento ainda não cadastrado pela imobiliária."}</p>
    </div>
  );
}
