import { ApplicationInitStatus } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Title } from '@angular/platform-browser';
import { TranslateService } from '@ngx-translate/core';
import { appConfig } from './app.config';
import translations from '../../public/i18n/de.json';

describe('German translation startup', () => {
  it('loads de.json through the HTTP loader before setting the browser title', async () => {
    TestBed.configureTestingModule({ providers: [...appConfig.providers, provideHttpClientTesting()] });
    const http = TestBed.inject(HttpTestingController);
    const initialization = TestBed.inject(ApplicationInitStatus);
    http.expectOne('./i18n/de.json').flush(translations);
    await initialization.donePromise;
    expect(TestBed.inject(TranslateService).instant('navigation.rfid')).toBe('RFID-Erfassung');
    expect(TestBed.inject(Title).getTitle()).toBe('Farblager · RFID & KI');
    http.verify();
    TestBed.resetTestingModule();
  });
});
