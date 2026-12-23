import { TestBed } from '@angular/core/testing';
import { AppComponent } from './app.component';
import { provideRouter } from '@angular/router';
import { MatSidenav } from '@angular/material/sidenav';
import { By } from '@angular/platform-browser';
import { ThemeService } from './core/services/theme.service';
import { provideTranslateService, TranslateLoader } from '@ngx-translate/core';
import { of } from 'rxjs';
import translations from '../../public/i18n/de.json';

describe('AppComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppComponent],
      providers: [provideRouter([]), provideTranslateService({
        lang: 'de', fallbackLang: 'de',
        loader: { provide: TranslateLoader, useValue: { getTranslation: () => of(translations) } },
      })],
    })
      .compileComponents();
  });

  it('should create the AppComponent', () => {
    const fixture = TestBed.createComponent(AppComponent);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('should render title', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    await fixture.whenStable();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('mat-toolbar')?.textContent).toContain('Farblager');
  });

  it('should toggle navigation from the toolbar', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    await fixture.whenStable();
    const navigation = fixture.debugElement.query(By.directive(MatSidenav)).componentInstance as MatSidenav;
    expect(navigation.opened).toBe(true);
    (fixture.nativeElement.querySelector('app-toolbar button') as HTMLButtonElement).click();
    await fixture.whenStable();
    expect(navigation.opened).toBe(false);
  });

  it('should switch both themes from the sidenav', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    await fixture.whenStable();
    const theme = TestBed.inject(ThemeService);
    const button = fixture.nativeElement.querySelector('.theme-button') as HTMLButtonElement;
    button.click();
    await fixture.whenStable();
    expect(theme.darkMode()).toBe(false);
    expect(document.documentElement.style.colorScheme).toBe('light');
    expect(button.textContent).toContain('Darkmode');
    button.click();
    await fixture.whenStable();
    expect(theme.darkMode()).toBe(true);
    expect(document.documentElement.style.colorScheme).toBe('dark');
  });
});
