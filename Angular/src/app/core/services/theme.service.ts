import { DOCUMENT } from '@angular/common';
import { inject, Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  private readonly document = inject(DOCUMENT);
  private readonly isDark = signal(true);
  readonly darkMode = this.isDark.asReadonly();

  toggle(): void {
    this.isDark.update(value => !value);
    this.document.documentElement.style.colorScheme = this.isDark() ? 'dark' : 'light';
  }
}
