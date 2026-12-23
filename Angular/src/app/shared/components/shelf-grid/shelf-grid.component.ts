import { Component, inject, Injector, input } from '@angular/core';
import { PercentPipe } from '@angular/common';
import { MatCardModule } from '@angular/material/card';
import { readableText, ShelfService } from '../../../core/services/shelf.service';
import { TranslatePipe } from '@ngx-translate/core';
import type { MatDialog } from '@angular/material/dialog';

@Component({
  selector: 'app-shelf-grid',
  imports: [MatCardModule, PercentPipe, TranslatePipe],
  templateUrl: './shelf-grid.component.html',
  styleUrl: './shelf-grid.component.scss',
})
export class ShelfGridComponent {
  readonly shelf = inject(ShelfService);
  readonly showConfidence = input(false);
  readonly readableText = readableText;
  private readonly injector = inject(Injector);
  private dialog?: MatDialog;

  async edit(slot: number, event?: Event): Promise<void> {
    event?.preventDefault();
    if (!this.shelf.loaded() || this.shelf.busy() || this.dialog?.openDialogs.length) return;
    const [{ MatDialog }, { SlotCorrectionComponent }] = await Promise.all([
      import('@angular/material/dialog'),
      import('../../../features/shelf/components/slot-correction/slot-correction.component'),
    ]);
    this.dialog = this.injector.get(MatDialog);
    const context = this.shelf.manualContext();
    if (!context || this.dialog.openDialogs.length) return;
    this.dialog.open(SlotCorrectionComponent, { data: { slot, context }, width: '560px', maxWidth: '95vw' });
  }

  colour(id: number | null) {
    return this.shelf.colours.find(colour => colour.id === id);
  }
}
