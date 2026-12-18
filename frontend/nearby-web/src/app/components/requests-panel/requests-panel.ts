import { DatePipe } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../services/api';

@Component({
  selector: 'app-requests-panel',
  imports: [RouterLink, DatePipe],
  templateUrl: './requests-panel.html',
  styleUrl: './requests-panel.css'
})
export class RequestsPanel implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);

  id = Number(this.route.snapshot.paramMap.get('id'));
  requests = signal<any[]>([]);
  loading = signal(true);
  error = signal('');
  actionError = signal('');
  busyId = signal<number | null>(null);
  private timer?: any;

  ngOnInit() {
    this.load();
    this.timer = setInterval(() => this.load(true), 5000); // controlla le nuove richieste
  }

  ngOnDestroy() { clearInterval(this.timer); }

  load(silent = false) {
    if (!silent) this.loading.set(true);
    this.api.listRequests(this.id).subscribe({
      next: r => { this.requests.set(r); this.loading.set(false); this.error.set(''); },
      error: e => {
        this.loading.set(false);
        if (!silent) this.error.set(this.msg(e));
      }
    });
  }

  decide(r: any, status: 'APPROVED' | 'REJECTED') {
    this.busyId.set(r.id);
    this.actionError.set('');
    this.api.decide(r.id, status).subscribe({
      next: () => {
        this.busyId.set(null);
        this.requests.update(l => l.filter(x => x.id !== r.id));
      },
      error: e => { this.busyId.set(null); this.actionError.set(this.msg(e)); }
    });
  }

  private msg(e: any): string {
    return e.status === 0 ? 'Server non raggiungibile: controlla che Flask sia acceso'
      : e.status === 403 ? 'Solo il proprietario può gestire le richieste'
      : e.status === 404 ? 'Stanza non trovata'
      : (e.error?.error ?? 'Errore imprevisto');
  }
}
