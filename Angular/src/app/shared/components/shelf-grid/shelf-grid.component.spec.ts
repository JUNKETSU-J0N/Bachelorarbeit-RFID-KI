import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { MatDialog } from '@angular/material/dialog';
import { TranslateLoader, provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { vi } from 'vitest';
import translations from '../../../../../public/i18n/de.json';
import { SHELF_SOCKET, ShelfService } from '../../../core/services/shelf.service';
import { ShelfGridComponent } from './shelf-grid.component';

describe('Shelf grid correction dialog', () => {
  it('opens the lazy Material dialog with the selected slot and protects empty slots visibly', async () => {
    TestBed.configureTestingModule({ imports: [ShelfGridComponent], providers: [
      provideHttpClient(), provideHttpClientTesting(), { provide: SHELF_SOCKET, useValue: () => ({ close: vi.fn() }) },
      provideTranslateService({ lang: 'de', fallbackLang: 'de',
        loader: { provide: TranslateLoader, useValue: { getTranslation: () => of(translations) } } }),
    ] });
    const http = TestBed.inject(HttpTestingController);
    TestBed.inject(ShelfService).connect();
    http.expectOne('/api/shelf').flush({ instanceId: 'test', revision: 7, measurementSession: 'session',
      mode: 'ki', configuration: { rows: 2, columns: 5 }, items: {
        1: { colourId: 102, source: 'rfid', tagCode: 'CBLU1020' },
        3: { colourId: 89, source: 'manual', tagCode: 'CBLU1021', corrected: true },
        4: { colourId: 1, source: 'manual', corrected: false },
        5: { colourId: 1, source: 'ki', confidence: .9 },
        6: { colourId: 1, source: 'test' },
      }, manualSlots: [2, 3], corrections: [] });
    const fixture = TestBed.createComponent(ShelfGridComponent);
    await fixture.whenStable();
    const cards = fixture.nativeElement.querySelectorAll('mat-card') as NodeListOf<HTMLElement>;
    expect(cards[1].getAttribute('aria-label')).toBe('Slot 2 korrigieren');
    expect(cards[1].textContent).toContain('Manuell geschützt');
    expect(cards[1].textContent).toContain('Leer');
    expect(cards[0].textContent).toContain('RFID-Scan');
    expect(cards[0].textContent).toContain('Topfkennung: CBLU1020');
    expect(cards[2].textContent).toContain('Manuell korrigiert');
    expect(cards[2].textContent).toContain('Topfkennung: CBLU1021');
    expect(cards[3].textContent).toContain('Manuell zugeordnet');
    expect(cards[4].textContent).toContain('KI-Erkennung');
    expect(cards[5].textContent).toContain('Testdaten');
    await fixture.componentInstance.edit(2);
    await fixture.whenStable();
    const dialog = TestBed.inject(MatDialog);
    expect(dialog.openDialogs).toHaveLength(1);
    expect(dialog.openDialogs[0].componentInstance.data).toEqual({ slot: 2,
      context: { measurementSession: 'session', expectedRevision: 7 } });
    expect(document.body.textContent).toContain('Automatische Erfassung freigeben');
    dialog.closeAll();
    await fixture.whenStable();
    http.verify();
    TestBed.resetTestingModule();
  });
});
