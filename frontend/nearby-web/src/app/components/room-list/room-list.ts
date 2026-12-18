import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../services/api';
import { AuthService } from '../../services/auth';

@Component({
  selector: 'app-room-list',
  imports: [RouterLink],
  templateUrl: './room-list.html',
  styleUrl: './room-list.css'
})
export class RoomList implements OnInit {
  private api = inject(ApiService);
  auth = inject(AuthService);

  rooms = signal<any[]>([]);
  loading = signal(true);
  error = signal('');

  ngOnInit() { this.load(); }

  load() {
    this.loading.set(true);
    this.error.set('');
    this.api.getRooms().subscribe({
      next: r => { this.rooms.set(r); this.loading.set(false); },
      error: e => {
        this.loading.set(false);
        this.error.set(
          e.status === 0 ? 'Server non raggiungibile: controlla che Flask sia acceso'
          : (e.error?.error ?? 'Errore imprevisto'));
      }
    });
  }
}
