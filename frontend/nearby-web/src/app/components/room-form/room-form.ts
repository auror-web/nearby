import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from '../../services/api';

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

  id: number | null = null;   // null = creazione, un numero = modifica
  loading = signal(false);    // caricamento della stanza da modificare
  saving = signal(false);     // invio in corso
  canEdit = signal(true);     // false se non sei il proprietario
  error = signal('');

  form = this.fb.nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(100)]],
    capacity: [10, [Validators.required, Validators.min(1), Validators.pattern(/^\d+$/)]],
  });

  ngOnInit() {
    const id = this.route.snapshot.paramMap.get('id');
    if (!id) return;                      // rotta /rooms/new: form vuoto
    this.id = Number(id);
    this.loading.set(true);
    this.api.getRoom(this.id).subscribe({
      next: r => {
        this.form.patchValue({ name: r.name, capacity: r.capacity });
        if (!r.is_owner) {
          this.canEdit.set(false);
          this.error.set('Solo il proprietario può modificare questa stanza');
        }
        this.loading.set(false);
      },
      error: e => { this.loading.set(false); this.error.set(this.messaggio(e)); }
    });
  }

  submit() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    this.error.set('');
    const dati = this.form.getRawValue();
    const chiamata = this.id === null
      ? this.api.createRoom(dati)            // POST
      : this.api.updateRoom(this.id, dati);  // PUT
    chiamata.subscribe({
      next: () => this.router.navigate(['/rooms']),
      error: e => { this.saving.set(false); this.error.set(this.messaggio(e)); }
    });
  }

  elimina() {
    if (this.id === null) return;
    if (!confirm('Eliminare definitivamente la stanza con richieste e messaggi?')) return;
    this.saving.set(true);
    this.error.set('');
    this.api.deleteRoom(this.id).subscribe({   // DELETE
      next: () => this.router.navigate(['/rooms']),
      error: e => { this.saving.set(false); this.error.set(this.messaggio(e)); }
    });
  }

  private messaggio(e: any): string {
    return e.status === 0 ? 'Server non raggiungibile: controlla che Flask sia acceso'
      : e.status === 404 ? 'Stanza non trovata'
      : e.status === 403 ? 'Non hai il permesso per questa operazione'
      : (e.error?.error ?? 'Errore imprevisto');
  }
}
