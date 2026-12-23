import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { TranslateLoader, provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { vi } from 'vitest';
import translations from '../../../../../../public/i18n/de.json';
import { SHELF_SOCKET, ShelfState } from '../../../../core/services/shelf.service';
import { TestPageComponent } from './test-page.component';

describe('Test page', () => {
  it('generates test colours on opening and rerolls through the backend', async () => {
    TestBed.configureTestingModule({ imports: [TestPageComponent], providers: [
      provideHttpClient(), provideHttpClientTesting(), provideRouter([]),
      { provide: SHELF_SOCKET, useValue: () => ({ close: vi.fn() }) },
      provideTranslateService({ lang: 'de', fallbackLang: 'de',
        loader: { provide: TranslateLoader, useValue: { getTranslation: () => of(translations) } } }),
    ] });
    const fixture = TestBed.createComponent(TestPageComponent);
    const http = TestBed.inject(HttpTestingController);
    const state: ShelfState = { instanceId: 'test', revision: 1, measurementSession: 'test',
      mode: 'test', configuration: { rows: 3, columns: 6 },
      items: Object.fromEntries(Array.from({ length: 18 }, (_, index) => [index + 1, { colourId: 1 }])) };
    http.expectOne('/api/shelf').flush({ ...state, mode: null, items: {} });
    await Promise.resolve();
    const initial = http.expectOne('/api/shelf/test');
    expect(initial.request.method).toBe('POST');
    initial.flush(state);
    await fixture.whenStable();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelectorAll('mat-card')).toHaveLength(18);
    expect(element.textContent).toContain('Zufällige Testdaten');
    expect(element.textContent).toContain('Dies sind keine Messwerte.');
    (element.querySelector('button') as HTMLButtonElement).click();
    await Promise.resolve();
    http.expectOne('/api/shelf/test').flush({ ...state, revision: 2, items: { ...state.items, 1: { colourId: 2 } } });
    await fixture.whenStable();
    expect(element.textContent).toContain('Administratum Grey');
    http.verify();
    TestBed.resetTestingModule();
  });
});
