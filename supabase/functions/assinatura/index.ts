// Assinar, conferir e cancelar pelo Mercado Pago. Colar em Edge Functions, no painel do Supabase, com o nome "assinatura".
// Precisa do segredo MP_TOKEN (o Access Token do Mercado Pago), guardado em Edge Functions > Secrets. Nunca escreva o token aqui.
//
// Quem diz se a pessoa pagou é sempre o Mercado Pago, perguntado daqui: nada que o programa mande é aceito como prova.
const PLANOS: Record<string, { valor: number; meses: number; nome: string }> = {
  mensal: { valor: 2, meses: 1, nome: "AI Dubber: assinatura mensal" },
  anual: { valor: 20, meses: 12, nome: "AI Dubber: assinatura anual" },
};
const VOLTA = "https://github.com/girakk15/ai-dubber";
const DIA = 86400000;
const ESPERA = 2 * DIA; // a primeira cobrança pode demorar depois de confirmada: enquanto isso, já libera
const POR_DIA = 10; // links de pagamento que uma conta pode criar por dia

const BASE = Deno.env.get("SUPABASE_URL")!;
const MESTRE = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") ?? "{}").default;

class Recusa extends Error {
  codigo: number;
  motivo: string;
  http: number;
  constructor(codigo: number, motivo: string, http = 0) {
    super(motivo);
    this.codigo = codigo;
    this.motivo = motivo;
    this.http = http;
  }
}
const responder = (d: unknown, codigo = 200) => new Response(JSON.stringify(d), { status: codigo, headers: { "Content-Type": "application/json" } });

async function banco(caminho: string, method = "GET", corpo?: unknown) {
  const r = await fetch(`${BASE}/rest/v1/${caminho}`, {
    method, body: corpo === undefined ? undefined : JSON.stringify(corpo),
    headers: { apikey: MESTRE, Authorization: `Bearer ${MESTRE}`, "Content-Type": "application/json", Prefer: "resolution=merge-duplicates,return=minimal" },
  });
  if (!r.ok) throw new Error(`banco ${method} ${caminho.split("?")[0]}: ${r.status} ${(await r.text()).slice(0, 200)}`);
  return method === "GET" ? await r.json() : null;
}

async function mp(caminho: string, method = "GET", corpo?: unknown) {
  const token = Deno.env.get("MP_TOKEN");
  if (!token) throw new Recusa(503, "sem_token");
  const r = await fetch(`https://api.mercadopago.com${caminho}`, {
    method, body: corpo === undefined ? undefined : JSON.stringify(corpo),
    headers: { Authorization: `Bearer ${token.trim()}`, "Content-Type": "application/json", ...(method === "POST" ? { "X-Idempotency-Key": crypto.randomUUID() } : {}) },
  });
  const texto = await r.text();
  if (!r.ok) {
    console.error(`mercado pago ${method} ${caminho.split("?")[0]}: ${r.status} ${texto.slice(0, 300)}`);
    throw new Recusa(502, "mercado_pago", r.status);
  }
  return JSON.parse(texto);
}

async function quem(req: Request): Promise<string> {
  const passe = req.headers.get("Authorization") ?? "";
  const r = await fetch(`${BASE}/auth/v1/user`, { headers: { apikey: MESTRE, Authorization: passe } });
  const u = r.ok ? await r.json() : null;
  if (!u?.id) throw new Recusa(401, "sem_conta");
  return u.id;
}

function somarMeses(data: number, meses: number) {
  const d = new Date(data), dia = d.getUTCDate();
  d.setUTCDate(1);
  d.setUTCMonth(d.getUTCMonth() + meses);
  d.setUTCDate(Math.min(dia, new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate())); // 31/01 + 1 mês = 28/02
  return d.getTime();
}

/** Até quando vale o que já foi pago. Pagamento devolvido ou contestado não conta. */
async function pagoAte(id: string, meses: number) {
  let ate = 0;
  for (let offset = 0, total = 1; offset < total && offset < 150; offset += 15) {
    const r = await mp(`/authorized_payments/search?preapproval_id=${encodeURIComponent(id)}&limit=15&offset=${offset}`);
    total = r.paging?.total ?? 0;
    for (const f of r.results ?? []) {
      const quando = Date.parse(f.debit_date ?? f.date_created);
      if (f.preapproval_id === id && f.payment?.status === "approved" && quando) ate = Math.max(ate, somarMeses(quando, meses));
    }
  }
  return ate;
}

/** Pergunta tudo de novo ao Mercado Pago e atualiza a assinatura da pessoa. */
async function conferir(usuario: string) {
  const agora = Date.now();
  const pedidos = await banco(`pedidos?usuario=eq.${usuario}&order=criado.desc&limit=30`);
  for (const p of pedidos) {
    if (p.situacao === "cancelled" && !(p.ate && Date.parse(p.ate) > agora)) continue;
    let a;
    try {
      a = await mp(`/preapproval/${encodeURIComponent(p.id)}`);
    } catch (ex) {
      // não existe para este token (por exemplo, feita no teste, com outra conta): não vale nada
      if (!(ex instanceof Recusa && ex.http === 404)) throw ex;
      Object.assign(p, { situacao: "cancelled", ate: null });
      await banco(`pedidos?id=eq.${encodeURIComponent(p.id)}`, "PATCH", { situacao: "cancelled", ate: null });
      continue;
    }
    if (a.external_reference !== usuario) throw new Error("assinatura de outra pessoa");
    const autorizado = p.autorizado ?? (a.status === "authorized" ? new Date(agora).toISOString() : null);
    let ate = a.status === "pending" ? 0 : await pagoAte(p.id, PLANOS[p.plano].meses);
    if (!ate && a.status === "authorized") ate = Date.parse(autorizado) + ESPERA;
    Object.assign(p, { situacao: a.status, autorizado, ate: ate ? new Date(ate).toISOString() : null });
    await banco(`pedidos?id=eq.${encodeURIComponent(p.id)}`, "PATCH", { situacao: p.situacao, autorizado: p.autorizado, ate: p.ate });
  }
  const valem = pedidos.filter((p: any) => p.ate).sort((a: any, b: any) => Date.parse(b.ate) - Date.parse(a.ate));
  if (!valem.length) {
    await banco(`assinaturas?usuario=eq.${usuario}`, "DELETE");
    return { plano: null, ate: null, renova: false, pedidos };
  }
  const ativo = valem.find((p: any) => p.situacao === "authorized");
  const a = { plano: (ativo ?? valem[0]).plano, ate: valem[0].ate, renova: !!ativo };
  await banco("assinaturas?on_conflict=usuario", "POST", { usuario, ...a, mudou: new Date(agora).toISOString() });
  return { ...a, pedidos };
}

async function assinar(usuario: string, d: any) {
  const plano = PLANOS[d.plano], email = String(d.email ?? "").trim().toLowerCase();
  if (!Object.hasOwn(PLANOS, d.plano) || email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new Recusa(400, "dados");
  const a = await conferir(usuario), agora = Date.now();
  if (a.pedidos.some((p: any) => p.situacao === "authorized" || p.situacao === "paused")) throw new Recusa(409, "ja_assina");
  if (a.pedidos.filter((p: any) => Date.parse(p.criado) > agora - DIA).length >= POR_DIA) throw new Recusa(429, "muitos");
  // um link antigo que ficou aberto não pode virar uma segunda assinatura
  for (const p of a.pedidos.filter((p: any) => p.situacao === "pending")) {
    await mp(`/preapproval/${encodeURIComponent(p.id)}`, "PUT", { status: "cancelled" }).catch((ex) => { if (!(ex instanceof Recusa && ex.http === 404)) throw ex; });
    await banco(`pedidos?id=eq.${encodeURIComponent(p.id)}`, "PATCH", { situacao: "cancelled" });
  }
  const recorrente: Record<string, unknown> = { frequency: plano.meses, frequency_type: "months", transaction_amount: plano.valor, currency_id: "BRL" };
  if (a.ate && Date.parse(a.ate) > agora + DIA) recorrente.start_date = a.ate; // cancelou e voltou: só cobra quando acabar o que já pagou
  const n = await mp("/preapproval", "POST", { reason: plano.nome, external_reference: usuario, payer_email: email, back_url: VOLTA, status: "pending", auto_recurring: recorrente });
  try {
    await banco("pedidos", "POST", { id: n.id, usuario, plano: d.plano });
  } catch (ex) {
    await mp(`/preapproval/${encodeURIComponent(n.id)}`, "PUT", { status: "cancelled" }); // sem registro, a pessoa pagaria sem receber
    throw ex;
  }
  return { link: n.init_point };
}

async function cancelar(usuario: string) {
  const pedidos = await banco(`pedidos?usuario=eq.${usuario}&situacao=in.(pending,authorized,paused)`);
  for (const p of pedidos) await mp(`/preapproval/${encodeURIComponent(p.id)}`, "PUT", { status: "cancelled" }).catch((ex) => { if (!(ex instanceof Recusa && ex.http === 404)) throw ex; });
  return await conferir(usuario);
}

Deno.serve(async (req: Request) => {
  try {
    if (req.method !== "POST") throw new Recusa(405, "metodo");
    const usuario = await quem(req), d = await req.json().catch(() => ({}));
    if (d?.acao === "assinar") return responder(await assinar(usuario, d));
    if (d?.acao !== "conferir" && d?.acao !== "cancelar") throw new Recusa(400, "acao");
    const { plano, ate, renova } = d.acao === "cancelar" ? await cancelar(usuario) : await conferir(usuario);
    return responder({ plano, ate, renova });
  } catch (ex) {
    if (ex instanceof Recusa) return responder({ error_code: ex.motivo }, ex.codigo);
    console.error(ex);
    return responder({ error_code: "interno" }, 500);
  }
});
