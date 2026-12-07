export const brl = (v: any) =>
  v == null || v === "" || isNaN(Number(v)) ? "-" : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const num = (v: any, d = 2) => (v == null || v === "" ? "-" : Number(v).toLocaleString("pt-BR", { maximumFractionDigits: d }));

/** Ordem natural (como o backend): "1" < "2" < "10"; "92" < "92A" < "92B" < "93A" < "100". Nunca ordem de texto puro. */
const chunks = (s: any) => String(s ?? "").trim().toUpperCase().match(/\d+|\D+/g) || [];
export function natCmp(a: any, b: any) {
  const x = chunks(a), y = chunks(b);
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    const dx = /^\d/.test(x[i]), dy = /^\d/.test(y[i]);
    if (dx && dy) { const d = Number(x[i]) - Number(y[i]); if (d) return d; }
    else if (dx !== dy) return dx ? -1 : 1;
    else if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
  }
  return x.length - y.length;
}
export const lotCmp = (a: any, b: any) => natCmp(a.quadra, b.quadra) || natCmp(a.lote, b.lote);


const pad = (n: number) => String(n).padStart(2, "0");
export const fmtDate = (s?: string | null) => {
  if (!s) return "-";
  if (/^\d{2}\/\d{2}\/\d{4}/.test(s)) return s.slice(0, 10);
  const d = new Date(s.length === 10 ? s + "T12:00:00" : s);
  return isNaN(d.getTime()) ? s : `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
};
export const fmtDateTime = (s?: string | null) => {
  if (!s) return "-";
  const d = new Date(s);
  return isNaN(d.getTime()) ? s : `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${String(d.getFullYear()).slice(2)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
};
export const todayISO = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };

// Telefones estrangeiros ficam como "+CC número"; "+55" vira o número nacional (como sempre foi gravado).
export const digits = (s: any): string => {
  const t = String(s || ""), d = t.replace(/\D/g, "");
  return /^\s*\+/.test(t) ? (d.startsWith("55") ? d.slice(2) : `+${d}`) : d;
};
export const PAISES: string[][] = [["55", "Brasil"], ["1", "EUA/Canadá"], ["351", "Portugal"], ["54", "Argentina"], ["595", "Paraguai"], ["598", "Uruguai"], ["56", "Chile"], ["57", "Colômbia"], ["51", "Peru"], ["591", "Bolívia"], ["34", "Espanha"], ["39", "Itália"], ["44", "Reino Unido"], ["49", "Alemanha"], ["33", "França"], ["353", "Irlanda"], ["41", "Suíça"], ["81", "Japão"]];
export const splitPhone = (v: any): [string, string] => {
  const d = digits(v);
  if (!d.startsWith("+")) return ["55", d];
  const n = d.slice(1), cc = PAISES.map((p) => p[0]).sort((a, b) => b.length - a.length).find((c) => n.startsWith(c)) || n.slice(0, 2);
  return [cc, n.slice(cc.length)];
};
export const waNum = (p: any) => { const d = digits(p); return d.startsWith("+") ? d.slice(1) : `55${d.replace(/^55(?=\d{10,11}$)/, "")}`; };
export const maskCPF = (v: any) => digits(v).slice(0, 11).replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2");
export const maskCNPJ = (v: any) =>
  digits(v).slice(0, 14).replace(/^(\d{2})(\d)/, "$1.$2").replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d)/, ".$1/$2").replace(/(\d{4})(\d)/, "$1-$2");
export const maskDoc = (v: any) => (digits(v).length > 11 ? maskCNPJ(v) : maskCPF(v));
// Configuração central (Configurações → Regional): países, máscaras e país padrão.
export const REGIONAL: { pais_padrao: string; masks: Record<string, { cel: string; fixo: string }> } = { pais_padrao: "55", masks: {} };
export const applyMask = (mask: string, d: string) => {
  if (!mask) return d.replace(/(\d{3})(?=\d)/g, "$1 ");
  let out = "", j = 0;
  for (const ch of mask) { if (j >= d.length) break; if (ch === "0") out += d[j++]; else out += ch; }
  return out + d.slice(j);
};
export const maskLocal = (cc: string, n: any) => { const d = String(digits(n)).replace(/^\+/, ""); const m = REGIONAL.masks[cc]; const cel = m ? (m.cel.match(/0/g) || []).length : 0; return applyMask(m ? (d.length >= cel ? m.cel : m.fixo) : "", d); };
export function setRegional(data: any) {
  PAISES.splice(0, PAISES.length, ...data.paises.map((p: any) => [p.ddi, p.nome]));
  REGIONAL.pais_padrao = data.pais_padrao;
  REGIONAL.masks = Object.fromEntries(data.paises.map((p: any) => [p.ddi, { cel: p.mascara_cel, fixo: p.mascara_fixo }]));
}
export const maskPhone = (v: any) => {
  const [cc, n] = splitPhone(v);
  if (cc !== "55") return n ? `+${cc} ${maskLocal(cc, n)}` : `+${cc} `;
  return maskBR(n);
};
const maskBR = (v: any) => {
  const d = digits(v).slice(0, 11);
  if (d.length <= 10) return d.replace(/(\d{2})(\d)/, "($1) $2").replace(/(\d{4})(\d)/, "$1-$2");
  return d.replace(/(\d{2})(\d)/, "($1) $2").replace(/(\d{5})(\d)/, "$1-$2");
};
export const maskCEP = (v: any) => digits(v).slice(0, 8).replace(/(\d{5})(\d)/, "$1-$2");
export const maskDateBR = (v: any) => digits(v).slice(0, 8).replace(/(\d{2})(\d)/, "$1/$2").replace(/(\d{2})(\d)/, "$1/$2");
export const isoToBR = (s?: string | null) => (s && /^\d{4}-\d{2}-\d{2}/.test(s) ? `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}` : s || "");
export const brToISO = (s: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(s) ? `${s.slice(6)}-${s.slice(3, 5)}-${s.slice(0, 2)}` : "");

export function validCPF(cpf: string) {
  const c = digits(cpf);
  if (c.length !== 11 || /^(\d)\1+$/.test(c)) return false;
  for (const i of [9, 10]) {
    let s = 0;
    for (let n = 0; n < i; n++) s += Number(c[n]) * (i + 1 - n);
    if (((s * 10) % 11) % 10 !== Number(c[i])) return false;
  }
  return true;
}

export async function viaCep(cep: string) {
  const d = digits(cep);
  if (d.length !== 8) return null;
  const j = await fetch(`https://viacep.com.br/ws/${d}/json/`).then((r) => r.json()).catch(() => ({ erro: true }));
  if (!j.erro) return j;
  const b = await fetch(`https://brasilapi.com.br/api/cep/v2/${d}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  return b ? { logradouro: b.street || "", bairro: b.neighborhood || "", localidade: b.city, uf: b.state } : null;
}

export const tempoRestante = (iso?: string | null) => {
  if (!iso) return "";
  const m = Math.max(0, Math.ceil((new Date(iso).getTime() - Date.now()) / 6e4));
  if (m >= 2880) { const h = Math.floor((m % 1440) / 60); return `${Math.floor(m / 1440)} dias${h ? ` ${h}h` : ""}`; }
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)}h${m % 60 ? String(m % 60).padStart(2, "0") : ""}`;
};
export const hoursLeft = (iso?: string | null) => (iso ? Math.round((new Date(iso).getTime() - Date.now()) / 36e5) : 0);
export const STATUS_LABEL: Record<string, string> = { disponivel: "Disponível", reservado: "Reservado", vendido: "Vendido", indisponivel: "Indisponível", bloqueado: "Bloqueado", suspenso: "Suspenso" };
export const firstName = (s?: string) => (s || "").split(" ")[0];

/** Converte links do sistema web (notificações) em rotas do app. */
export function mapLink(link?: string | null): string | null {
  if (!link) return null;
  const [path, query] = link.split("?");
  const q = query ? `?${query}` : "";
  const m = (re: RegExp) => path.match(re)?.[1];
  if (m(/^\/propostas\/(.+)$/)) return `/proposta/${m(/^\/propostas\/(.+)$/)}`;
  if (m(/^\/orcamentos\/(.+)$/)) return `/orcamento/${m(/^\/orcamentos\/(.+)$/)}${q}`;
  if (m(/^\/imoveis\/(.+)$/)) return `/imovel/${m(/^\/imoveis\/(.+)$/)}`;
  if (m(/^\/clientes\/(.+)$/)) return `/pessoa/${m(/^\/clientes\/(.+)$/)}?tipo=cliente`;
  if (m(/^\/proprietarios\/(.+)$/)) return `/pessoa/${m(/^\/proprietarios\/(.+)$/)}?tipo=proprietario`;
  if (m(/^\/pessoas\/(.+)$/)) return `/pessoa/${m(/^\/pessoas\/(.+)$/)}${q}`;
  if (path === "/espelho") return `/espelho${q}`;
  if (path === "/" || path === "") return "/";
  if (path === "/clientes") return "/pessoas?tipo=cliente";
  if (path === "/autocadastros") return "/autocadastros";
  if (m(/^\/autocadastro\/(.+)$/)) return `/autocadastro/${m(/^\/autocadastro\/(.+)$/)}`;
  if (m(/^\/autocadastros\/(.+)$/)) return `/autocadastro/${m(/^\/autocadastros\/(.+)$/)}`;
  if (path === "/equipe") return "/equipe";
  if (path === "/proprietarios") return "/pessoas?tipo=proprietario";
  if (m(/^\/leads\/(.+)$/)) return `/lead/${m(/^\/leads\/(.+)$/)}`;
  if (path === "/solicitacoes" && /abrir=/.test(q)) return `/solicitacoes?abrir=${q.match(/abrir=([^&]+)/)?.[1]}`;
  if (path === "/meus-leads") return /lead=/.test(q) ? `/lead/${q.match(/lead=([^&]+)/)?.[1]}` : "/leads";
  if (path === "/leads" && /lead=/.test(q)) return `/lead/${q.match(/lead=([^&]+)/)?.[1]}`;
  return `${path}${q}`;
}
