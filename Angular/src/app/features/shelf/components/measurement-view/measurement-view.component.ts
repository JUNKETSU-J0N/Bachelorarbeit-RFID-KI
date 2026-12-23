import { Component, effect, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { TranslatePipe } from '@ngx-translate/core';
import { ShelfGridComponent } from '../../../../shared/components/shelf-grid/shelf-grid.component';
import { MeasurementMode, ShelfService } from '../../../../core/services/shelf.service';

@Component({
  selector: 'app-measurement-view',
  imports: [ShelfGridComponent, RouterLink, MatButtonModule, TranslatePipe],
  templateUrl: './measurement-view.component.html',
  styleUrl: './measurement-view.component.scss',
})
export class MeasurementViewComponent {
  readonly shelf = inject(ShelfService);
  readonly mode = input.required<MeasurementMode>();

  constructor() {
    this.shelf.connect();
    effect(() => this.activate(this.mode()));
  }

  activate(mode: MeasurementMode): void {
    void this.shelf.selectMode(mode).catch(() => {});
  }

  scan(): void { void this.shelf.scanRfid().catch(() => {}); }

  scanColour(): string | undefined {
    return this.shelf.colours.find(colour => colour.id === this.shelf.scanResult()?.colourId)?.name;
  }
}
