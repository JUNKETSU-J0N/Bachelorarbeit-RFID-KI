import { Component } from '@angular/core';
import { MeasurementViewComponent } from '../../../shelf/components/measurement-view/measurement-view.component';

@Component({
  selector: 'app-rfid-page',
  imports: [MeasurementViewComponent],
  templateUrl: './rfid-page.component.html',
  styleUrl: './rfid-page.component.scss',
})
export class RfidPageComponent {}
