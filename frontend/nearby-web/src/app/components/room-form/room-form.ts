import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from '../../services/api';

@Component({
  selector: 'app-room-form',
  imports: [ReactiveFormsModule, RouterLink],  templateUrl: './room-form.html',
  styleUrl: './room-form.css',
})
export class RoomForm implements OnInit {
  private fb = inject(FormBuilder);
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);

  roomId: number | null = null;

  loading = signal(false);
  saving = signal(false);
  error = signal('');
  isOwner = signal(true);

  form = this.fb.nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(100)]],
    capacity: [10, [Validators.required, Validators.min(1)]]
  });

  ngOnInit() {
    const id = this.route.snapshot.paramMap.get('id');

    if (id) {
      this.roomId = Number(id);
      this.loadRoom();
    }
  }

  loadRoom() {
    if (this.roomId === null) return;

    this.loading.set(true);
    this.error.set('');

    this.api.getRoom(this.roomId).subscribe({
      next: room => {
        this.form.patchValue({
          name: room.name,
          capacity: room.capacity
        });

        this.isOwner.set(room.is_owner);
        this.loading.set(false);

        if (!room.is_owner) {
          this.error.set('Solo il proprietario può modificare questa stanza.');
        }
      },
      error: e => {
        this.loading.set(false);
        this.error.set(
          e.status === 0
            ? 'Server non raggiungibile: controlla che Flask sia acceso'
            : (e.error?.error ?? 'Errore imprevisto')
        );
      }
    });
  }

  salva() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    if (this.roomId !== null && !this.isOwner()) {
      return;
    }

    this.saving.set(true);
    this.error.set('');

    const dati = this.form.getRawValue();

    const richiesta = this.roomId === null
      ? this.api.createRoom(dati)
      : this.api.updateRoom(this.roomId, dati);

    richiesta.subscribe({
      next: () => {
        this.saving.set(false);

        if (this.roomId === null) {
          this.router.navigate(['/rooms']);
        } else {
          this.router.navigate(['/rooms', this.roomId]);
        }
      },
      error: e => {
        this.saving.set(false);
        this.error.set(
          e.status === 0
            ? 'Server non raggiungibile: controlla che Flask sia acceso'
            : (e.error?.error ?? 'Errore durante il salvataggio')
        );
      }
    });
  }
}