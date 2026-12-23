import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { TranslateLoader, provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { vi } from 'vitest';
import translations from '../../../../../../public/i18n/de.json';
import { SHELF_SOCKET, ShelfService, ShelfState } from '../../../../core/services/shelf.service';
import { SlotCorrectionComponent } from './slot-correction.component';

describe('Slot correction', () => {
  const state: ShelfState = { instanceId: 'test', revision: 4, measurementSession: 'session', mode: 'ki',
    configuration: { rows: 2, columns: 5 }, items: { 2: { colourId: 1, confidence: .91 }, 6: { colourId: 102 } },
    manualSlots: [2], corrections: [] };
  let http: HttpTestingController;
  let socket: WebSocket;
  let close: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    socket = { close: vi.fn() } as unknown as WebSocket;
    close = vi.fn();
    TestBed.configureTestingModule({ imports: [SlotCorrectionComponent], providers: [
      provideHttpClient(), provideHttpClientTesting(), { provide: SHELF_SOCKET, useValue: () => socket },
      { provide: MAT_DIALOG_DATA, useValue: { slot: 2, context: { measurementSession: 'session', expectedRevision: 4 } } },
      { provide: MatDialogRef, useValue: { close, disableClose: false } },
      provideTranslateService({ lang: 'de', fallbackLang: 'de',
        loader: { provide: TranslateLoader, useValue: { getTranslation: () => of(translations) } } }),
    ] });
    http = TestBed.inject(HttpTestingController);
    TestBed.inject(ShelfService).connect();
    http.expectOne('/api/shelf').flush(state);
  });
  afterEach(() => { http.verify(); TestBed.resetTestingModule(); });

  it('shows targeted scan only in RFID mode and assigns the dialog slot after confirmation', async () => {
    const fixture = TestBed.createComponent(SlotCorrectionComponent);
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).not.toContain('Scannen und diesem Slot zuordnen');
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify({ ...state, mode: 'rfid' }) }));
    await fixture.whenStable();
    const button = Array.from(fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>)
      .find(button => button.textContent?.includes('Scannen und diesem Slot zuordnen'))!;
    button.click();
    button.click();
    await Promise.resolve();
    const request = http.expectOne('/api/shelf/slots/2/scan');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toMatchObject({ measurementSession: 'session', expectedRevision: 4 });
    expect(request.request.body.requestId).toMatch(/^[A-Za-z0-9-]+$/);
    expect(close).not.toHaveBeenCalled();
    request.flush({ action: 'assign', slot: 2, tagCode: 'CBLU1020', colourId: 102,
      state: { ...state, mode: 'rfid', revision: 5, items: { 2: { colourId: 102, tagCode: 'CBLU1020', source: 'rfid' } } } });
    await fixture.whenStable();
    expect(close).toHaveBeenCalledOnce();
    expect(TestBed.inject(ShelfService).slots()[1].item?.tagCode).toBe('CBLU1020');
    expect(TestBed.inject(ShelfService).slots()[1].manual).toBe(true);
    expect(TestBed.inject(ShelfService).slots()[5].item).toBeUndefined();
  });

  it('keeps the dialog and existing colour on a failed targeted scan', async () => {
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify({ ...state, mode: 'rfid' }) }));
    const fixture = TestBed.createComponent(SlotCorrectionComponent);
    const operation = fixture.componentInstance.apply('scan');
    await Promise.resolve();
    http.expectOne('/api/shelf/slots/2/scan').flush({ code: 'noTags' }, { status: 400, statusText: 'Bad Request' });
    await operation;
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('Kein Tag erkannt');
    expect(TestBed.inject(ShelfService).slots()[1].item?.colourId).toBe(1);
    expect(close).not.toHaveBeenCalled();
    expect(fixture.componentInstance.saving()).toBe(false);
  });

  it('clears explicitly with session and revision while keeping dialog open until confirmed', async () => {
    const fixture = TestBed.createComponent(SlotCorrectionComponent);
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('Slot leeren');
    const operation = fixture.componentInstance.apply('clear');
    await Promise.resolve();
    const request = http.expectOne('/api/shelf/slots/2/manual');
    expect(request.request.body).toEqual({ colourId: null, measurementSession: 'session', expectedRevision: 4 });
    expect(close).not.toHaveBeenCalled();
    request.flush({ ...state, revision: 5, items: { 6: state.items[6] } });
    await operation;
    expect(close).toHaveBeenCalledOnce();
    expect(TestBed.inject(ShelfService).slots()[1].manual).toBe(true);
  });

  it('requests an occupied target for an atomic backend swap', async () => {
    const fixture = TestBed.createComponent(SlotCorrectionComponent);
    fixture.componentInstance.targetSlot = 6;
    const operation = fixture.componentInstance.apply('move');
    await Promise.resolve();
    const request = http.expectOne('/api/shelf/slots/2/move');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ targetSlot: 6, measurementSession: 'session', expectedRevision: 4 });
    request.flush({ ...state, revision: 5, items: { 2: state.items[6], 6: state.items[2] }, manualSlots: [2, 6] });
    await operation;
    expect(TestBed.inject(ShelfService).slots()[5].item?.colourId).toBe(1);
  });

  it('rejects a stale dialog after a live update and explains how to reopen', async () => {
    const fixture = TestBed.createComponent(SlotCorrectionComponent);
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify({ ...state, revision: 5 }) }));
    await fixture.whenStable();
    await fixture.componentInstance.apply('save');
    http.expectNone('/api/shelf/slots/2/manual');
    expect(fixture.nativeElement.textContent).toContain('den Slot erneut öffnen');
    expect(close).not.toHaveBeenCalled();
  });

  it('releases protection only after backend confirmation and displays correction history', async () => {
    socket.onmessage!(new MessageEvent('message', { data: JSON.stringify({ ...state, corrections: [
      { revision: 4, timestamp: '2026-10-03T18:00:00Z', action: 'correct', changes: [
        { slot: 2, before: { colourId: 102, confidence: .91 }, after: { colourId: 1, confidence: null } },
      ] },
    ] }) }));
    const fixture = TestBed.createComponent(SlotCorrectionComponent);
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('Macragge Blue');
    expect(fixture.nativeElement.textContent).toContain('Abaddon Black');
    const operation = fixture.componentInstance.apply('release');
    await Promise.resolve();
    const request = http.expectOne('/api/shelf/slots/2/release');
    request.flush({ ...state, revision: 5, manualSlots: [] });
    await operation;
    expect(TestBed.inject(ShelfService).slots()[1].manual).toBe(false);
  });
});
