import { DOCUMENT } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { computed, DestroyRef, inject, Injectable, InjectionToken, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import catalogue from '../../../../../data/citadel-colours.json';

export type MeasurementMode = 'ki' | 'rfid';
export interface ShelfItem {
  colourId: number | null; confidence?: number | null;
  source?: 'ki' | 'rfid' | 'manual' | 'test'; tagCode?: string | null; corrected?: boolean;
}
export interface RfidScanResult { state: ShelfState; action: 'in' | 'out'; slot: number; tagCode: string; colourId: number | null; }
export interface SlotScanResult { state: ShelfState; action: 'assign'; slot: number; tagCode: string; colourId: number; }
export interface Correction {
  revision: number; timestamp: string; action: 'correct' | 'move' | 'swap' | 'release' | 'scan';
  changes: { slot: number; before: ShelfItem | null; after: ShelfItem | null }[];
}
export interface ManualContext { measurementSession: string; expectedRevision: number; }
export interface ShelfState {
  instanceId: string;
  revision: number;
  measurementSession: string;
  configuration: { rows: number; columns: number };
  mode: MeasurementMode | 'test' | null;
  items: Record<number, ShelfItem>;
  manualSlots?: number[];
  corrections?: Correction[];
}
export const SHELF_SOCKET = new InjectionToken<(url: string) => WebSocket>('Shelf WebSocket', {
  providedIn: 'root', factory: () => url => new WebSocket(url),
});

export function readableText(hex: string): string {
  const channels = hex.slice(1).match(/.{2}/g)!.map(value => {
    const channel = parseInt(value, 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  const luminance = channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
  return luminance > 0.179 ? '#000000' : '#ffffff';
}

@Injectable({ providedIn: 'root' })
export class ShelfService {
  private readonly http = inject(HttpClient);
  private readonly document = inject(DOCUMENT);
  private readonly createSocket = inject(SHELF_SOCKET);
  private readonly state = signal<ShelfState | null>(null);
  readonly colours = catalogue.colors;
  readonly configuration = computed(() => this.state()?.configuration ?? { rows: 2, columns: 5 }, {
    equal: (previous, next) => previous.rows === next.rows && previous.columns === next.columns,
  });
  readonly mode = computed(() => this.state()?.mode ?? null);
  readonly loaded = computed(() => this.state() !== null);
  readonly connection = signal<'connecting' | 'connected' | 'disconnected'>('disconnected');
  readonly error = signal('');
  readonly busy = signal(false);
  readonly scanResult = signal<RfidScanResult | null>(null);
  readonly manualContext = computed<ManualContext | null>(() => {
    const state = this.state();
    return state ? { measurementSession: state.measurementSession, expectedRevision: state.revision } : null;
  });
  readonly corrections = computed(() => this.state()?.corrections ?? []);
  readonly slots = computed(() => Array.from(
    { length: this.configuration().rows * this.configuration().columns },
    (_, index) => ({ number: index + 1, item: this.state()?.items[index + 1],
      manual: this.state()?.manualSlots?.includes(index + 1) ?? false }),
  ));
  private socket?: WebSocket;
  private reconnect?: ReturnType<typeof setTimeout>;
  private started = false;
  private destroyed = false;
  private commandQueue: Promise<void> = Promise.resolve();
  private scanInFlight?: Promise<void>;
  private readonly previousInstances = new Set<string>();

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      this.destroyed = true;
      clearTimeout(this.reconnect);
      this.socket?.close();
    });
  }

  connect(): void {
    if (this.started) return;
    this.started = true;
    this.openSocket();
    this.refresh();
  }

  private openSocket(): void {
    if (this.destroyed) return;
    this.connection.set('connecting');
    const location = this.document.location;
    const socket = this.createSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/shelf`);
    this.socket = socket;
    socket.onmessage = event => {
      try {
        this.accept(JSON.parse(event.data));
        this.connection.set('connected');
      } catch { this.error.set('errors.invalidMessage'); }
    };
    socket.onopen = () => this.refresh();
    socket.onerror = () => {
      this.error.set('errors.liveUnavailable');
      socket.close();
    };
    socket.onclose = () => {
      this.connection.set('disconnected');
      if (!this.destroyed) this.reconnect = setTimeout(() => this.openSocket(), 2000);
    };
  }

  private refresh(): void {
    this.http.get<ShelfState>('/api/shelf').subscribe({
      next: state => this.accept(state),
      error: error => this.reportError(error),
    });
  }

  private accept(next: ShelfState): void {
    if (this.previousInstances.has(next.instanceId)) return;
    const current = this.state();
    if (current?.instanceId === next.instanceId && next.revision < current.revision) return;
    if (current && current.instanceId !== next.instanceId) this.previousInstances.add(current.instanceId);
    if (current?.measurementSession !== next.measurementSession) this.scanResult.set(null);
    this.state.set(next);
    this.error.set('');
  }

  configure(rows: number, columns: number): Promise<void> {
    if (!Number.isInteger(rows) || !Number.isInteger(columns) || rows < 1 || columns < 1 || rows * columns > 20) {
      return Promise.reject(new Error('errors.invalidDimensions'));
    }
    return this.command('/configuration', { rows, columns });
  }

  selectMode(mode: MeasurementMode): Promise<void> {
    return this.command('/mode', { mode });
  }

  generateTestState(): Promise<void> {
    return this.command('/test', {}, 'POST');
  }

  correctSlot(slot: number, colourId: number | null, context: ManualContext): Promise<void> {
    return this.command(`/slots/${slot}/manual`, { ...context, colourId });
  }
  moveSlot(slot: number, targetSlot: number, context: ManualContext): Promise<void> {
    return this.command(`/slots/${slot}/move`, { ...context, targetSlot }, 'POST');
  }
  releaseSlot(slot: number, context: ManualContext): Promise<void> {
    return this.command(`/slots/${slot}/release`, context, 'POST');
  }

  scanSlot(slot: number, context: ManualContext): Promise<void> {
    return this.enqueue(async () => {
      if (this.mode() !== 'rfid') throw new Error('rfid.errors.inactiveMode');
      const result = await firstValueFrom(this.http.post<SlotScanResult>(`/api/shelf/slots/${slot}/scan`, {
        ...context, requestId: globalThis.crypto.randomUUID(),
      }));
      this.accept(result.state);
    });
  }

  scanRfid(): Promise<void> {
    if (this.scanInFlight) return this.scanInFlight;
    this.scanResult.set(null);
    const operation = this.enqueue(async () => {
      const context = this.manualContext();
      if (!context || this.mode() !== 'rfid') throw new Error('rfid.errors.inactiveMode');
      const result = await firstValueFrom(this.http.post<RfidScanResult>('/api/rfid/scan', {
        ...context, requestId: globalThis.crypto.randomUUID(),
      }));
      this.accept(result.state);
      const current = this.state();
      if (current?.instanceId === result.state.instanceId && current.measurementSession === result.state.measurementSession) this.scanResult.set(result);
    });
    this.scanInFlight = operation;
    void operation.then(() => this.scanInFlight = undefined, () => this.scanInFlight = undefined);
    return operation;
  }

  private command(path: string, body: unknown, method: 'PUT' | 'POST' = 'PUT'): Promise<void> {
    return this.enqueue(async () => {
      const state = await firstValueFrom(this.http.request<ShelfState>(method, `/api/shelf${path}`, { body }));
      this.accept(state);
    });
  }

  private enqueue(operation: () => Promise<void>): Promise<void> {
    const task = this.commandQueue.then(async () => {
      this.busy.set(true);
      try {
        await operation();
      } catch (error) {
        this.reportError(error);
        throw new Error(this.error());
      } finally { this.busy.set(false); }
    });
    this.commandQueue = task.catch(() => {});
    return task;
  }

  private reportError(error: unknown): void {
    if (error instanceof Error && error.message === 'rfid.errors.inactiveMode') {
      this.error.set(error.message);
      return;
    }
    const response = error as HttpErrorResponse;
    const scanErrors = ['invalidRequest', 'inactiveMode', 'staleState', 'unknownTag', 'protectedSlot', 'shelfFull',
      'readerUnavailable', 'readerError', 'noTags', 'multipleTags', 'invalidTag'];
    if (scanErrors.includes(response.error?.code)) {
      this.error.set(`rfid.errors.${response.error.code}`);
      return;
    }
    this.error.set(response.status === 409 ? 'errors.conflict' : response.status === 400
      ? 'errors.rejected'
      : 'errors.backendUnavailable');
  }
}
