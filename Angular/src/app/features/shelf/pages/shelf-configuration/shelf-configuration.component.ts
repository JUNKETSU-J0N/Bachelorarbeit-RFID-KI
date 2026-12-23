import { Component, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { TranslatePipe } from '@ngx-translate/core';
import { ShelfService } from '../../../../core/services/shelf.service';

@Component({
  selector: 'app-shelf-configuration',
  imports: [FormsModule, MatFormFieldModule, MatInputModule, MatButtonModule, TranslatePipe],
  templateUrl: './shelf-configuration.component.html',
  styleUrl: './shelf-configuration.component.scss',
})
export class ShelfConfigurationComponent {
  readonly shelf = inject(ShelfService);
  rows = this.shelf.configuration().rows;
  columns = this.shelf.configuration().columns;
  readonly message = signal('');

  constructor() {
    this.shelf.connect();
    effect(() => {
      const configuration = this.shelf.configuration();
      this.rows = configuration.rows;
      this.columns = configuration.columns;
    });
  }

  async save(): Promise<void> {
    try {
      await this.shelf.configure(this.rows, this.columns);
      this.message.set('configuration.saved');
    } catch (error) {
      this.message.set((error as Error).message);
    }
  }
}
