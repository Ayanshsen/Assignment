/* Task 2 is an independent TypeScript HTTP client; it consumes Task 1 only over HTTP. */
declare const require: (name: string) => any;
declare const process: { env: Record<string, string | undefined>; stdout: { write(value: string): void } };
const { createServer } = require('node:http');
const { randomUUID } = require('node:crypto');

type Source = { title: string; url: string; relevance: number; images?: unknown[] };
type KnowledgeResult = { answer: string; status: string; sources: Source[]; needs_human: boolean };
type ReviewRequest = { item_id: string; action: 'approve'|'edit_and_approve'|'reject'|'escalate'; final_reply?: string; reviewer?: string; reason?: string };
const KB_URL = process.env.KNOWLEDGE_BRAIN_URL ?? 'http://127.0.0.1:8000';
const PORT = Number(process.env.PORT ?? 3001);

function categoryOf(s: string): string {
  const t = s.toLowerCase();
  if (/refund|cancel|cancellation/.test(t)) return 'refund_cancellation';
  if (/broken|error|not working|failed|stopped/.test(t)) return 'troubleshooting';
  if (/complaint|unacceptable|angry|terrible|broke our/.test(t)) return 'complaint';
  if (/quote|cost|price|how much/.test(t)) return 'quote_request';
  if (/add a feature|build|custom|booking feature/.test(t)) return 'project_request';
  if (/following up|any update|did you receive/.test(t)) return 'follow_up';
  return 'how_to';
}
function send(res: any, status: number, payload: unknown): void {
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(payload));
}
function readJson(req: any): Promise<any> {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (chunk: string) => { raw += chunk; if (raw.length > 1_000_000) reject(new Error('Request too large')); });
    req.on('end', () => { try { resolve(JSON.parse(raw || '{}')); } catch { reject(new Error('Invalid JSON')); } });
    req.on('error', reject);
  });
}
async function post(path: string, payload: unknown): Promise<any> {
  const response = await fetch(`${KB_URL}${path}`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify(payload), signal: AbortSignal.timeout(10_000)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(`Knowledge Brain returned ${response.status}: ${JSON.stringify(data)}`);
  return data;
}

const server = createServer(async (req: any, res: any) => {
  if (req.method === 'GET' && req.url === '/health') return send(res, 200, { status: 'ok', service: 'typescript-inbox-agent' });
  if (req.method === 'POST' && req.url === '/draft') {
    try {
      const body = await readJson(req);
      if (typeof body.email !== 'string' || body.email.trim().length < 5 || body.email.length > 12_000) return send(res, 400, { error: 'email must contain 5–12000 characters' });
      const email: string = body.email;
      const category = categoryOf(email);
      const highRisk = ['refund_cancellation','complaint','quote_request','project_request'].includes(category);
      // Call Task 1's Knowledge Brain API; never fabricate a reply if it is unavailable.
      const kb = await post('/query', { question: email }) as KnowledgeResult;
      const promptConfig = await (await fetch(`${KB_URL}/inbox/prompt-config/${category}`, {signal: AbortSignal.timeout(10_000)})).json() as {version:string;instruction:string};
      const concise = (promptConfig.instruction ?? '').toLowerCase().includes('concise');
      const draft = kb.status === 'answered' && !kb.needs_human
        ? (concise ? `Hello,\n\n${kb.answer}\n\nBest regards, Customer Support` : `Hello,\n\nThank you for contacting us. Based on our documentation: ${kb.answer}\n\nPlease let us know if you need clarification.\n\nBest regards, Customer Support`)
        : 'Hello,\n\nThank you for contacting us. A support specialist needs to verify the details before we provide an answer. We will follow up after review.\n\nBest regards, Customer Support';
      const id = randomUUID();
      const saved = await post('/inbox/import', { item_id: id, email, category, risk: highRisk ? 'high' : 'moderate', draft, sources: kb.sources ?? [], prompt_version: promptConfig.version });
      return send(res, 200, { ...saved, needs_human: highRisk || kb.needs_human, approval_required: true, knowledge_status: kb.status });
    } catch (e) { return send(res, 503, { error: 'Knowledge service unavailable; no factual reply was generated.', detail: String(e) }); }
  }
  if (req.method === 'POST' && req.url === '/review') {
    try {
      const body = await readJson(req) as ReviewRequest;
      if (!body.item_id || !['approve','edit_and_approve','reject','escalate'].includes(body.action)) return send(res, 400, { error: 'item_id and a valid review action are required' });
      const result = await post('/inbox/review', body);
      return send(res, 200, result);
    } catch (e) { return send(res, 502, { error: String(e) }); }
  }
  return send(res, 404, { error: 'Not found' });
});
server.listen(PORT, () => process.stdout.write(`Inbox Agent listening on ${PORT}\n`));
