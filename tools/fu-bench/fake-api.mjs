// A stand-in for the Claude API: no model, no money.  It answers FAKE_TEXT and logs what was asked.
import http from 'node:http';
import { appendFileSync } from 'node:fs';

http.createServer((req, res) => {
  const raw = [];
  req.on('data', (c) => raw.push(c)).on('end', () => {
    if (!req.url.startsWith('/v1/messages') || req.method !== 'POST') { res.writeHead(404).end('{}'); return; }
    const body = JSON.parse(Buffer.concat(raw).toString());
    if (req.url.includes('count_tokens')) { res.end('{"input_tokens":1000}'); return; }
    const usage = { input_tokens: 2000, cache_read_input_tokens: 0, cache_creation_input_tokens: 0, output_tokens: 100 };
    if (process.env.FAKE_LOG) {
      appendFileSync(process.env.FAKE_LOG, JSON.stringify({ model: body.model, tools: (body.tools ?? []).length, max: body.max_tokens }) + '\n');
    }
    const message = { id: 'msg_f', type: 'message', role: 'assistant', model: body.model, stop_sequence: null };
    const text = process.env.FAKE_TEXT ?? 'fine';
    if (!body.stream) {
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ ...message, content: [{ type: 'text', text }], stop_reason: 'end_turn', usage }));
      return;
    }
    res.writeHead(200, { 'content-type': 'text/event-stream' });
    const send = (type, o) => res.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...o })}\n\n`);
    send('message_start', { message: { ...message, content: [], stop_reason: null, usage } });
    send('content_block_start', { index: 0, content_block: { type: 'text', text: '' } });
    send('content_block_delta', { index: 0, delta: { type: 'text_delta', text } });
    send('content_block_stop', { index: 0 });
    send('message_delta', { delta: { stop_reason: 'end_turn', stop_sequence: null }, usage });
    send('message_stop', {});
    res.end();
  });
}).listen(Number(process.env.FAKE_PORT ?? 8397), '127.0.0.1');
