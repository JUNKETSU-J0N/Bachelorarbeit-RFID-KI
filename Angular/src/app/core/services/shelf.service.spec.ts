import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { vi } from 'vitest';
import { ShelfService, readableText, SHELF_SOCKET, ShelfState } from './shelf.service';

describe('ShelfService backend connection', () => {
  let shelf: ShelfService;
  let http: HttpTestingController;
  let socket: WebSocket;
  const state = (revision = 0, items: ShelfState['items'] = {}): ShelfState => ({
    instanceId: 'server-1', revision, measurementSession: 'session-1',
    configuration: { rows: 2, columns: 5 }, mode: 'ki', items,
  });

  beforeEach(() => {
    socket = { close: vi.fn(), onopen: null, onmessage: null, onerror: null, onclose: null } as unknown as WebSocket;
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting(),
      { provide: SHELF_SOCKET, useValue: () => socket }] });
    shelf = TestBed.inject(ShelfService);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => { http.verify(); TestBed.resetTestingModule(); vi.useRealTimers(); });

  it('loads authoritative state and ignores older live updates', () => {
    shelf.connect();
    http.expectOne('/api/shelf').flush(state());
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify(state(2, { 1: { colourId: 1, confidence: .9 } })) }));
    expect(shelf.slots()[0].item?.colourId).toBe(1);
    expect(shelf.connection()).toBe('connected');
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify(state(1)) }));
    expect(shelf.slots()[0].item?.colourId).toBe(1);
  });

  it('does not change configuration until the server confirms it', async () => {
    const operation = shelf.configure(4, 5);
    await Promise.resolve();
    expect(shelf.configuration()).toEqual({ rows: 2, columns: 5 });
    const request = http.expectOne('/api/shelf/configuration');
    expect(request.request.method).toBe('PUT');
    expect(request.request.body).toEqual({ rows: 4, columns: 5 });
    request.flush({ ...state(1), configuration: { rows: 4, columns: 5 } });
    await operation;
    expect(shelf.slots()).toHaveLength(20);
  });

  it('rejects invalid dimensions without making a request', async () => {
    for (const [rows, columns] of [[0, 5], [2, 11], [1.5, 5], [-1, 5], [NaN, 2]]) {
      await expect(shelf.configure(rows, columns)).rejects.toThrow();
    }
    http.expectNone('/api/shelf/configuration');
  });

  it('submits mode selection and shows a backend error without inventing a mode', async () => {
    const operation = shelf.selectMode('rfid');
    const rejected = expect(operation).rejects.toThrow();
    await Promise.resolve();
    http.expectOne('/api/shelf/mode').flush('Offline', { status: 503, statusText: 'Unavailable' });
    await rejected;
    expect(shelf.mode()).toBeNull();
    expect(shelf.error()).toBe('errors.backendUnavailable');
  });

  it('accepts the fresh state after a backend restart', () => {
    shelf.connect();
    http.expectOne('/api/shelf').flush(state(50, { 1: { colourId: 1 } }));
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify({ ...state(), instanceId: 'server-2' }) }));
    expect(shelf.slots()[0].item).toBeUndefined();
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify(state(51, { 1: { colourId: 1 } })) }));
    expect(shelf.slots()[0].item).toBeUndefined();
  });

  it('reconnects and fetches the current state without resetting the mode', () => {
    vi.useFakeTimers();
    shelf.connect();
    http.expectOne('/api/shelf').flush(state());
    socket.onclose!(new CloseEvent('close'));
    expect(shelf.connection()).toBe('disconnected');
    vi.advanceTimersByTime(2000);
    expect(shelf.connection()).toBe('connecting');
    socket.onopen!(new Event('open'));
    http.expectOne('/api/shelf').flush(state(2, { 1: { colourId: 1 } }));
    http.expectNone('/api/shelf/mode');
    expect(shelf.slots()[0].item?.colourId).toBe(1);
  });

  it('keeps the configuration stable during occupancy updates', () => {
    shelf.connect();
    http.expectOne('/api/shelf').flush(state());
    const configuration = shelf.configuration();
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify(state(1, { 1: { colourId: 1 } })) }));
    expect(shelf.configuration()).toBe(configuration);
  });

  it('chooses readable text for dark and light paints', () => {
    expect(readableText('#231F20')).toBe('#ffffff');
    expect(readableText('#C8FF00')).toBe('#000000');
  });

  it('keeps repeated clicks in one pending RFID scan and waits for backend confirmation', async () => {
    shelf.connect();
    http.expectOne('/api/shelf').flush({ ...state(), mode: 'rfid' });
    const operation = shelf.scanRfid();
    expect(shelf.scanRfid()).toBe(operation);
    await Promise.resolve();
    expect(shelf.busy()).toBe(true);
    expect(shelf.slots()[0].item).toBeUndefined();
    const request = http.expectOne('/api/rfid/scan');
    request.flush({ action: 'in', slot: 1, tagCode: 'CBLK0010', colourId: 1,
      state: { ...state(1, { 1: { colourId: 1, source: 'rfid', tagCode: 'CBLK0010' } }), mode: 'rfid' } });
    await operation;
    expect(shelf.scanResult()?.action).toBe('in');
    expect(shelf.slots()[0].item?.tagCode).toBe('CBLK0010');
    expect(shelf.busy()).toBe(false);
  });

  it('does not display scan results from a session reset during the response', async () => {
    shelf.connect();
    http.expectOne('/api/shelf').flush({ ...state(), mode: 'rfid' });
    const operation = shelf.scanRfid();
    await Promise.resolve();
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify({ ...state(3), mode: 'rfid', measurementSession: 'new-session' }) }));
    http.expectOne('/api/rfid/scan').flush({ action: 'in', slot: 1, tagCode: 'CBLK0010', colourId: 1,
      state: { ...state(1, { 1: { colourId: 1 } }), mode: 'rfid' } });
    await operation;
    expect(shelf.scanResult()).toBeNull();
    expect(shelf.slots()[0].item).toBeUndefined();
  });

  it('requests test values from the backend without changing the grid locally', async () => {
    const operation = shelf.generateTestState();
    await Promise.resolve();
    const request = http.expectOne('/api/shelf/test');
    expect(request.request.method).toBe('POST');
    expect(shelf.mode()).toBeNull();
    request.flush({ ...state(1, { 1: { colourId: 1 } }), mode: 'test', configuration: { rows: 3, columns: 6 } });
    await operation;
    expect(shelf.mode()).toBe('test');
    expect(shelf.slots()).toHaveLength(18);
    expect(shelf.slots()[0].item?.colourId).toBe(1);
  });
});
