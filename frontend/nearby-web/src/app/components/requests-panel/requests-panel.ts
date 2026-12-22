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

//classe e attributi per il request panel
export class RequestsPanel implements OnInit, OnDestroy {
  //dammi una copia già pronta di questo strumento e mettila in questa variabile
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);

  //prende l'id della rotta e la trasforma in number
  id = Number(this.route.snapshot.paramMap.get('id'));
  //lista delle richieste gestita con un signal
  requests = signal<any[]>([]);
  //il componente nasce con il caricamento perchè sta aspettando dati
  loading = signal(true);
  error = signal('');
  //errore specifico
  actionError = signal('');
  //Tiene traccia dell'id della singola richiesta su cui è in corso un'operazione in quel momento (es. 42), oppure null quando nessuna richiesta è impegnata. 
  //Serve per disabilitare i pulsanti solo su quella riga mentre aspetta la risposta del server.
  busyId = signal<number | null>(null);
  private timer?: any;

  //avvia timer
  ngOnInit() {
    this.load();
    this.timer = setInterval(() => this.load(true), 5000); // controlla le nuove richieste
  }

  //ferma il timer
  ngOnDestroy() { clearInterval(this.timer); }

  //controlla se ci sono nuove richieste
  //se sta caricando mostra lo spinner
  //altrimenti smetti di caricare e cancella eventuali errori precedenti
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
    //blocca le righe e pulisce gli errori
    this.busyId.set(r.id);
    this.actionError.set('');
    //Chiama il metodo decide di ApiService (che invia una PATCH a /requests/:reqId con { status }) e si iscrive alla risposta.
    this.api.decide(r.id, status).subscribe({
      next: () => {
        this.busyId.set(null);
        //In questo modo la richiesta appena gestita sparisce subito dall'elenco delle richieste pendenti nella vista.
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
