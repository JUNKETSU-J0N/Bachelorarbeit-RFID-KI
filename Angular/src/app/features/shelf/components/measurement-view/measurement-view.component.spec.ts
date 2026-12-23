import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { provideTranslateService, TranslateLoader } from '@ngx-translate/core';
import { of } from 'rxjs';
import { vi } from 'vitest';
import translations from '../../../../../../public/i18n/de.json';
import { MeasurementViewComponent } from './measurement-view.component';
import { SHELF_SOCKET, ShelfState } from '../../../../core/services/shelf.service';

describe('Translated measurement view', () => {
  it('activates RFID once and renders backend slots with German labels', async () => {
    TestBed.configureTestingModule({ imports: [MeasurementViewComponent], providers: [
      provideHttpClient(), provideHttpClientTesting(), provideRouter([]),
      { provide: SHELF_SOCKET, useValue: () => ({ close: vi.fn() }) },
      provideTranslateService({ lang: 'de', fallbackLang: 'de',
        loader: { provide: TranslateLoader, useValue: { getTranslation: () => of(translations) } } }),
    ] });
    const fixture = TestBed.createComponent(MeasurementViewComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.componentRef.setInput('mode', 'rfid');
    const state: ShelfState = { instanceId: 'test', revision: 1, measurementSession: 'test',
      mode: null, configuration: { rows: 2, columns: 5 }, items: {} };
    http.expectOne('/api/shelf').flush(state);
    fixture.detectChanges();
    await Promise.resolve();
    const request = http.expectOne('/api/shelf/mode');
    expect(request.request.body).toEqual({ mode: 'rfid' });
    request.flush({ ...state, mode: 'rfid', revision: 2, items: { 1: { colourId: 1 } } });
    await fixture.whenStable();
    const rendered = fixture.nativeElement as HTMLElement;
    expect(rendered.querySelector('h1')?.textContent).toContain('RFID-Erfassung');
    expect(rendered.querySelectorAll('mat-card')).toHaveLength(10);
    expect(rendered.textContent).toContain('Slot 1');
    expect(rendered.textContent).toContain('Abaddon Black');
    expect(rendered.textContent).toContain('HEX: #231F20');
    expect(rendered.textContent).not.toContain('navigation.rfid');
    const scanButton = rendered.querySelector('button') as HTMLButtonElement;
    expect(scanButton.textContent).toContain('Jetzt scannen');
    scanButton.click();
    await Promise.resolve();
    const scan = http.expectOne('/api/rfid/scan');
    expect(scan.request.body.measurementSession).toBe('test');
    expect(scan.request.body.expectedRevision).toBe(2);
    expect(scan.request.body.requestId).toMatch(/^[0-9a-f-]{36}$/);
    scan.flush({ action: 'in', slot: 2, tagCode: 'CBLU1020', colourId: 102,
      state: { ...state, mode: 'rfid', revision: 3, items: { 2: { colourId: 102, tagCode: 'CBLU1020', source: 'rfid' } } } });
    await fixture.whenStable();
    expect(rendered.textContent).toContain('RFID-Scan');
    expect(rendered.textContent).toContain('Topfkennung: CBLU1020');
    expect(rendered.textContent).toContain('in Slot 2 eingebucht');
    scanButton.click();
    await Promise.resolve();
    http.expectOne('/api/rfid/scan').flush({ code: 'protectedSlot', tagCode: 'CBLU1020' }, { status: 409, statusText: 'Conflict' });
    await fixture.whenStable();
    expect(rendered.querySelector('[role="alert"]')?.textContent).toContain('zuerst die automatische Erfassung');
    expect(rendered.textContent).toContain('Topfkennung: CBLU1020');
    http.verify();
    TestBed.resetTestingModule();
  });
});
