// Integrationstest für einen separaten lokalen Testlauf: verändert und leert das Regal.
import assert from 'node:assert/strict';

const base = process.argv[2] ?? 'http://localhost:4200';
const received = [];
const socket = new WebSocket(base.replace(/^http/, 'ws') + '/ws/shelf');
socket.addEventListener('message', event => received.push(JSON.parse(event.data)));

async function request() {
  const response = await fetch(base + '/api/shelf', { signal: AbortSignal.timeout(5000) });
  const text = await response.text();
  assert.equal(response.status, 200, text);
  return JSON.parse(text);
}

async function put(path, body) {
  const response = await fetch(base + '/api/shelf' + path, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body), signal: AbortSignal.timeout(5000),
  });
  const text = await response.text();
  assert.equal(response.status, 200, text);
  return JSON.parse(text);
}

async function waitFor(predicate) {
  const deadline = Date.now() + 5000;
  while (Date.now() < deadline) {
    const state = received.find(predicate);
    if (state) return state;
    await new Promise(resolve => setTimeout(resolve, 25));
  }
  throw new Error('Erwarteter WebSocket-Zustand fehlt.');
}

try {
  await waitFor(state => typeof state.instanceId === 'string');
  await request();
  const configuration = await put('/configuration', { rows: 4, columns: 5 });
  await waitFor(state => state.revision === configuration.revision && state.configuration.rows === 4);
  const mode = await put('/mode', { mode: 'rfid' });
  const occupied = await put('/slots/1', {
    mode: 'rfid', measurementSession: mode.measurementSession,
    item: { colourId: 1, confidence: null },
  });
  await waitFor(state => state.revision === occupied.revision && state.items['1']?.colourId === 1);
  const cleared = await put('/configuration', { rows: 2, columns: 5 });
  await waitFor(state => state.revision === cleared.revision && Object.keys(state.items).length === 0);
  console.log('REST und WebSocket über Angular-Proxy erfolgreich: Konfiguration, Modus, Belegung, Zurücksetzen.');
} finally { socket.close(); }
