import { Component } from '@angular/core';
import { MeasurementViewComponent } from '../../../shelf/components/measurement-view/measurement-view.component';

@Component({
  selector: 'app-ki-page',
  imports: [MeasurementViewComponent],
  templateUrl: './ki-page.component.html',
  styleUrl: './ki-page.component.scss',
})
export class KiPageComponent {}
