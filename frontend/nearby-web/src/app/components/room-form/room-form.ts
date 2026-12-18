import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from '../../services/api';

const MAX_CAPACITY = 100;

@Component({
  selector: 'app-room-form',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './room-form.html',
  styleUrl: './room-form.css'
})

export class RoomForm implements OnInit {

  private fb = inject(FormBuilder);
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);

  maxCapacity = MAX_CAPACITY;

  form = this.fb.nonNullable.group({
    name: ['', [
      Validators.required,
      Validators.maxLength(100)
    ]],
    capacity: [10, [
      Validators.required,
      Validators.min(1),
      Validators.max(MAX_CAPACITY),
      Validators.pattern(/^\d+$/)
    ]]
  });

  id: number | null = null;

  loading = signal(false);
  saving = signal(false);
  canEdit = signal(true);
  error = signal('');

  // INIZIALIZZAZIONE
  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id');

    if (!id) return;

    this.id = Number(id);
    this.loading.set(true);

    this.api.getRoom(this.id).subscribe({
      next: r => {
        this.form.patchValue({
          name: r.name,
          capacity: r.capacity
        });

        if (!r.is_owner) {
          this.canEdit.set(false);
          this.error.set(
            'Solo il proprietario può modificare questa stanza'
          );
        }

        this.loading.set(false);
      },
      error: e => {
        this.loading.set(false);
        this.error.set(this.messaggio(e));
      }
    });
  }

  // CREA O MODIFICA STANZA
  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.saving.set(true);
    this.error.set('');

    const dati = this.form.getRawValue();

    const chiamata = this.id === null
      ? this.api.createRoom(dati)
      : this.api.updateRoom(this.id, dati);

    chiamata.subscribe({
      next: () => {
        this.router.navigate(['/rooms']);
      },
      error: e => {
        this.saving.set(false);
        this.error.set(this.messaggio(e));
      }
    });
  }

  // ELIMINA STANZA
  elimina(): void {
    if (this.id === null) return;

    if (!confirm(
      'Eliminare definitivamente la stanza con richieste e messaggi?'
    )) return;

    this.saving.set(true);
    this.error.set('');

    this.api.deleteRoom(this.id).subscribe({
      next: () => {
        this.router.navigate(['/rooms']);
      },
      error: e => {
        this.saving.set(false);
        this.error.set(this.messaggio(e));
      }
    });
  }

  // GESTIONE ERRORI
  private messaggio(e: any): string {
    return e.status === 0
      ? 'Server non raggiungibile: controlla che Flask sia acceso'
      : e.status === 404
      ? 'Stanza non trovata'
      : e.status === 403
      ? 'Non hai il permesso per questa operazione'
      : (e.error?.error ?? 'Errore imprevisto');
  }
}