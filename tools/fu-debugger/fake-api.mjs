// A scripted stand-in for the Claude API: no model, no money.  Turn 1 calls Bash, turn 2 gives the structured answer,
// turn 3 ends.  Every request body goes to FAKE_LOG, one a line.
import http from 'node:http';
import { appendFileSync } from 'node:fs';
let n = 0;
http.createServer((req, res) => {
  const raw = [];
  req.on('data', (c) => raw.push(c)).on('end', () => {
    if (req.method !== 'POST' || !req.url.startsWith('/v1/messages')) { res.writeHead(404).end('{}'); return; }
    const body = JSON.parse(Buffer.concat(raw).toString());
    if (req.url.includes('count_tokens')) { res.end('{"input_tokens":1000}'); return; }
    appendFileSync(process.env.FAKE_LOG, JSON.stringify(body) + '\n');
    const seen = JSON.stringify(body.messages);
    const step = seen.includes('"name":"StructuredOutput"') ? 2 : seen.includes('tool_result') ? 1 : 0;
    const block = step === 0 ? { type: 'tool_use', id: `toolu_${++n}`, name: 'Bash', input: { command: process.env.FAKE_BASH } }
      : step === 1 ? { type: 'tool_use', id: `toolu_${++n}`, name: 'StructuredOutput', input: { found: true, file: 'a.c:1', cause: 'scripted', evidence: 'none', confidence: 1, missing: [] } }
      : { type: 'text', text: 'done' };
    const usage = { input_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 100,
      cache_creation: { ephemeral_5m_input_tokens: 0, ephemeral_1h_input_tokens: 100 }, output_tokens: 1 };
    const send = (type, o) => res.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...o })}\n\n`);
    const stop = block.type === 'tool_use' ? 'tool_use' : 'end_turn';
    res.writeHead(200, { 'content-type': 'text/event-stream' });
    send('message_start', { message: { id: `msg_${Date.now()}_${n}`, type: 'message', role: 'assistant', model: body.model, content: [], stop_reason: null, stop_sequence: null, usage } });
    send('content_block_start', { index: 0, content_block: block.type === 'text' ? { type: 'text', text: '' } : { ...block, input: {} } });
    send('content_block_delta', { index: 0, delta: block.type === 'text' ? { type: 'text_delta', text: block.text } : { type: 'input_json_delta', partial_json: JSON.stringify(block.input) } });
    send('content_block_stop', { index: 0 });
    send('message_delta', { delta: { stop_reason: stop, stop_sequence: null }, usage: { ...usage, output_tokens: 20 } });
    send('message_stop', {}); res.end();
  });
}).listen(Number(process.env.FAKE_PORT ?? 8398), '127.0.0.1');
