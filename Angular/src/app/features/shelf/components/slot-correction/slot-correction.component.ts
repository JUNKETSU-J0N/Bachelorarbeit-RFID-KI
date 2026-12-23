import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DatePipe, PercentPipe } from '@angular/common';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { TranslatePipe } from '@ngx-translate/core';
import { ManualContext, ShelfItem, ShelfService } from '../../../../core/services/shelf.service';

@Component({
  selector: 'app-slot-correction',
  imports: [FormsModule, DatePipe, PercentPipe, MatDialogModule, MatButtonModule, MatFormFieldModule, MatSelectModule, TranslatePipe],
  templateUrl: './slot-correction.component.html',
  styleUrl: './slot-correction.component.scss',
})
export class SlotCorrectionComponent {
  readonly shelf = inject(ShelfService);
  readonly data = inject<{ slot: number; context: ManualContext }>(MAT_DIALOG_DATA);
  private readonly dialog = inject(MatDialogRef<SlotCorrectionComponent>);
  readonly slot = computed(() => this.shelf.slots().find(slot => slot.number === this.data.slot));
  readonly history = computed(() => this.shelf.corrections().filter(entry => entry.changes.some(change => change.slot === this.data.slot)).slice().reverse());
  readonly stale = computed(() => {
    const context = this.shelf.manualContext();
    return context?.measurementSession !== this.data.context.measurementSession || context?.expectedRevision !== this.data.context.expectedRevision;
  });
  readonly saving = signal(false);
  readonly error = signal('');
  colourId: number | null = this.slot()?.item?.colourId ?? null;
  targetSlot: number | null = null;
  readonly colours = this.shelf.colours.slice().sort((a, b) => a.name.localeCompare(b.name));
  readonly targets = computed(() => this.shelf.slots().filter(slot => slot.number !== this.data.slot));

  colourName(item: ShelfItem | null): string | undefined {
    return this.shelf.colours.find(colour => colour.id === item?.colourId)?.name;
  }

  async apply(action: 'save' | 'clear' | 'move' | 'release' | 'scan'): Promise<void> {
    if (this.saving() || this.stale()) return;
    this.saving.set(true);
    this.error.set('');
    this.dialog.disableClose = true;
    try {
      if (action === 'scan') {
        await this.shelf.scanSlot(this.data.slot, this.data.context);
      } else if (action === 'move') {
        if (this.targetSlot === null) return;
        await this.shelf.moveSlot(this.data.slot, this.targetSlot, this.data.context);
      } else if (action === 'release') {
        await this.shelf.releaseSlot(this.data.slot, this.data.context);
      } else {
        await this.shelf.correctSlot(this.data.slot, action === 'clear' ? null : this.colourId, this.data.context);
      }
      this.dialog.close();
    } catch (error) {
      this.error.set(error instanceof Error ? error.message : 'errors.backendUnavailable');
    } finally {
      this.saving.set(false);
      this.dialog.disableClose = false;
    }
  }
}
