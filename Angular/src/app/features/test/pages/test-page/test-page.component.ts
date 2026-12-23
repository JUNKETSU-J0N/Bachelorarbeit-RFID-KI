import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { TranslatePipe } from '@ngx-translate/core';
import { ShelfService } from '../../../../core/services/shelf.service';
import { ShelfGridComponent } from '../../../../shared/components/shelf-grid/shelf-grid.component';

@Component({
  selector: 'app-test-page',
  imports: [RouterLink, MatButtonModule, TranslatePipe, ShelfGridComponent],
  templateUrl: './test-page.component.html',
  styleUrl: './test-page.component.scss',
})
export class TestPageComponent {
  readonly shelf = inject(ShelfService);

  constructor() {
    this.shelf.connect();
    this.generate();
  }

  generate(): void {
    void this.shelf.generateTestState().catch(() => {});
  }
}
