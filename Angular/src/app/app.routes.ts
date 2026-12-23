import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', redirectTo: 'ki', pathMatch: 'full' },
  { path: 'ki', loadComponent: () => import('./features/ki/pages/ki-page/ki-page.component').then(module => module.KiPageComponent) },
  { path: 'rfid', loadComponent: () => import('./features/rfid/pages/rfid-page/rfid-page.component').then(module => module.RfidPageComponent) },
  { path: 'test', loadComponent: () => import('./features/test/pages/test-page/test-page.component').then(module => module.TestPageComponent) },
  { path: 'regalkonfiguration', loadComponent: () => import('./features/shelf/pages/shelf-configuration/shelf-configuration.component').then(module => module.ShelfConfigurationComponent) },
  { path: '**', redirectTo: 'ki' },
];
