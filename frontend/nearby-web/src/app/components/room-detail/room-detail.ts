import { Component, ElementRef, OnDestroy, OnInit, effect, inject, signal, viewChild } from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { ApiService } from '../../services/api';
import { AuthService } from '../../services/auth';

@Component({
  selector: 'app-room-detail',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './room-detail.html',
  styleUrl: './room-detail.css'
})
export class RoomDetail implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);
  auth = inject(AuthService);

  id = Number(this.route.snapshot.paramMap.get('id'));

  // stato della pagina
  room = signal<any>(null);
  reqStatus = signal('NOT_REQUESTED');
  loading = signal(true);
  error = signal('');
  actionError = signal('');
  busy = signal(false);

  // chat
  messages = signal<any[]>([]);
  //connessione tramite web socket
  wsOnline = signal(false);
  chatError = signal('');
  sending = signal(false);
  //posso resettare è diventa vuota non null, ma non può essere null o maggiore di 2000
  text = new FormControl('', { nonNullable: true, validators: [Validators.required, Validators.maxLength(2000)] });
  //incapsula l'elemento DOM nativo HTML
  box = viewChild<ElementRef<HTMLElement>>('box');

  // disegno
  drawings = signal<any[]>([]);
  drawError = signal('');
  //Indica se c'è un'operazione in corso legata al disegno
  drawBusy = signal(false);
  color = signal('#000000');
  //spessore del tratto
  size = signal(3);
  //gomma
  eraser = signal(false);
  canvas = viewChild<ElementRef<HTMLCanvasElement>>('cv');
  private drawingNow = false;

  private ws?: WebSocket;
  private timer?: any;
  private chatStarted = false;


  // ---------- canavas ----------
  constructor() {
    // appena il canvas compare, lo riempio di bianco (altrimenti il PNG sarebbe trasparente)
    effect(() => {
      const c = this.canvas();
      if (c) this.resetCanvas(c.nativeElement);
    });
  }

  //attivo timer
  ngOnInit() {
    this.refresh();
    this.timer = setInterval(() => this.tick(), 3000);
  }

  //disattivo timer
  ngOnDestroy() {
    clearInterval(this.timer);
    this.closeWs();
  }

  // ---------- stanza e richiesta di accesso ----------
  refresh(silent = false) {
    if (!silent) this.loading.set(true);
    this.error.set('');
    this.api.getRoom(this.id).subscribe({
      next: r => {
        this.room.set(r);
        this.loading.set(false);
        if (r.is_member) {
          this.startChat();
        } else {
          this.stopChat();
          this.api.myRequest(this.id).subscribe({ next: s => this.reqStatus.set(s.status) });
        }
      },
      error: e => {
        this.loading.set(false);
        if (!silent) this.error.set(this.msg(e));
      }
    });
  }

  //appena viene inviata è in pending
  requestAccess() { this.act(this.api.sendRequest(this.id), () => this.reqStatus.set('PENDING')); }
  //chiede al server di far rientrare l'utente nella stanza corrente (
  rejoin() { this.act(this.api.joinRoom(this.id), () => this.refresh(true)); }


  leave() {
    if (!confirm('Vuoi uscire dalla stanza?')) return;
    this.act(this.api.leaveRoom(this.id), () => this.refresh(true));
  }

  //-----------Gestione caricamento ed errori-----------------
  private act(obs: Observable<any>, ok: () => void) {
    this.busy.set(true);
    this.actionError.set('');
    obs.subscribe({
      next: () => { this.busy.set(false); ok(); },
      error: e => { this.busy.set(false); this.actionError.set(this.msg(e)); }
    });
  }

  // ogni 3 secondi: se sono in attesa controllo se mi hanno approvato; se sono dentro aggiorno disegni (e messaggi senza WebSocket)
  private tick() {
    const r = this.room();
    if (!r) return;
    if (!r.is_member) {
      if (this.reqStatus() === 'PENDING') this.refresh(true);
      return;
    }
    this.loadDrawings();
    if (!this.wsOnline()) this.loadMessages();
  }

  // ---------- chat ----------
  private startChat() {
    if (this.chatStarted) return;
    this.chatStarted = true;
    this.loadMessages();
    this.loadDrawings();
    this.openWs();
  }

  private stopChat() {
    this.chatStarted = false;
    this.closeWs();
    this.messages.set([]);
    this.drawings.set([]);
  }

  //-------------ws----------------
  private openWs() {
    const ws = new WebSocket('ws://' + window.location.hostname + ':8000/ws/rooms/' + this.id + '?token=' + this.auth.token);    
    this.ws = ws;
    ws.onopen = () => this.wsOnline.set(true);
    ws.onclose = () => { if (this.ws === ws) this.wsOnline.set(false); };
    ws.onmessage = ev => {
      const m = JSON.parse(ev.data);
      if (m.error) { this.chatError.set(m.error); return; }
      this.messages.update(l => (l.some(x => x.id === m.id) ? l : [...l, m]));
      this.scrollDown();
    };
  }

  private closeWs() {
    const w = this.ws;
    this.ws = undefined;
    this.wsOnline.set(false);
    w?.close();
  }

  //------------messages anche senza ws-------------------
  loadMessages() {
    this.api.getMessages(this.id).subscribe({
      next: m => { this.messages.set(m); this.scrollDown(); },
      error: e => { if (e.status === 403) this.refresh(true); }
    });
  }

  send() {
    const body = this.text.value.trim();
    if (!body) { this.text.markAsTouched(); return; }
    this.chatError.set('');
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ body }));   // il server salva e rimanda a tutti
      this.text.reset();
    } else {
      this.sending.set(true);                    // senza WebSocket uso l'API REST
      this.api.sendMessage(this.id, body).subscribe({
        next: () => { this.sending.set(false); this.text.reset(); this.loadMessages(); },
        error: e => { this.sending.set(false); this.chatError.set(this.msg(e)); }
      });
    }
  }

  private scrollDown() {
    setTimeout(() => {
      const b = this.box()?.nativeElement;
      if (b) b.scrollTop = b.scrollHeight;
    });
  }

  // ---------- disegno ----------
  loadDrawings() {
    this.api.getDrawings(this.id).subscribe({ next: d => this.drawings.set(d), error: () => {} });
  }

  fileUrl(path: string) { return this.api.fileUrl(path); }
  setColor(v: string) { this.color.set(v); this.eraser.set(false); }
  setSize(v: string) { this.size.set(Number(v)); }

  //riempie l'intera area del canvas con il colore bianco
  private resetCanvas(c: HTMLCanvasElement) {
    const ctx = c.getContext('2d')!;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, c.width, c.height);
  }

  //cancella tutto
  clearCanvas() {
    const c = this.canvas()?.nativeElement;
    if (c) this.resetCanvas(c);
  }

  //converte la posizione del puntatore dalle dimensioni visive del canvas a quelle interne del disegno.
  private point(e: PointerEvent, c: HTMLCanvasElement) {
    const r = c.getBoundingClientRect();
    return { x: (e.clientX - r.left) * c.width / r.width, y: (e.clientY - r.top) * c.height / r.height };
  }

  //imposta spessore, estremità e giunzioni arrotondate del tratto e il colore (bianco se la gomma è attiva, altrimenti quello scelto).
  private applyStyle(ctx: CanvasRenderingContext2D) {
    ctx.lineWidth = this.size();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = this.eraser() ? '#ffffff' : this.color();
  }

  //avvia tratto
  start(e: PointerEvent) {
    const c = this.canvas()?.nativeElement;
    if (!c) return;
    this.drawingNow = true;
    c.setPointerCapture(e.pointerId);
    const ctx = c.getContext('2d')!;
    this.applyStyle(ctx);
    const p = this.point(e, c);
    ctx.beginPath();
    ctx.moveTo(p.x, p.y);
    ctx.lineTo(p.x + 0.1, p.y);
    ctx.stroke();
  }

  //prolunga tratto
  move(e: PointerEvent) {
    if (!this.drawingNow) return;
    const c = this.canvas()?.nativeElement;
    if (!c) return;
    const ctx = c.getContext('2d')!;
    this.applyStyle(ctx);
    const p = this.point(e, c);
    ctx.lineTo(p.x, p.y);
    ctx.stroke();
  }

  //ferma tratto
  stop() { this.drawingNow = false; }

  //invia disegno
  sendDrawing() {
    const c = this.canvas()?.nativeElement;
    if (!c) return;
    this.drawError.set('');
    this.drawBusy.set(true);
    c.toBlob(blob => {
      if (!blob) { this.drawBusy.set(false); return; }
      this.api.uploadDrawing(this.id, blob).subscribe({
        next: () => { this.drawBusy.set(false); this.resetCanvas(c); this.loadDrawings(); },
        error: e => { this.drawBusy.set(false); this.drawError.set(this.msg(e)); }
      });
    }, 'image/png');
  }

  // ---------- errori ----------
  private msg(e: any): string {
    return e.status === 0 ? 'Server non raggiungibile: controlla che Flask sia acceso'
      : e.status === 404 ? 'Stanza non trovata'
      : e.status === 413 ? 'Disegno troppo grande'
      : (e.error?.error ?? 'Errore imprevisto');
  }
}
