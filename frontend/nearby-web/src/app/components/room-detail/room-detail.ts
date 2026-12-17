import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from '../../services/api';
import { AuthService } from '../../services/auth';


@Component({
  selector: 'app-room-detail',
  imports: [RouterLink],
  templateUrl: './room-detail.html',
  styleUrl: './room-detail.css',
})
export class RoomDetail implements OnInit {
  private route = inject(ActivatedRoute);
  private api = inject(ApiService);
  private auth = inject(AuthService);
  private router = inject(Router);

  room = signal<any>(null);
  loading = signal(true);
  error = signal('');


  ngOnInit() {
    this.loadRoom();
  }

  loadRoom() {
  const id = Number(this.route.snapshot.paramMap.get('id'));


  this.loading.set(true);
  this.error.set('');

  this.api.getRoom(id).subscribe({
    next: data => {
      console.log('Dati ricevuti dal backend:', data);

      this.room.set(data);
      this.loading.set(false);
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
  elimina() {
  if (!this.room() || !this.room().is_owner) {
    return;
  }

  const conferma = confirm(
    `Vuoi davvero eliminare la stanza "${this.room().name}"?`
  );

  if (!conferma) return;

  this.error.set('');

  this.api.deleteRoom(this.room().id).subscribe({
    next: () => {
      this.router.navigate(['/rooms']);
    },
    error: e => {
      this.error.set(
        e.status === 0
          ? 'Server non raggiungibile: controlla che Flask sia acceso'
          : (e.error?.error ?? 'Errore durante l’eliminazione')
      );
    }
  });
}

}