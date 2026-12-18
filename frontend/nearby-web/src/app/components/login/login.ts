import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../services/api';
import { AuthService } from '../../services/auth';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule],
  templateUrl: './login.html',
  styleUrl: './login.css'
})

//dammi una copia già pronta di questo strumento e mettila in questa variabile
export class Login {
  //form reattivo tipo per login registrazione ecc...
  private fb = inject(FormBuilder);
  //parla col backend
  private api = inject(ApiService);
  //autenticazione
  private auth = inject(AuthService);
  //cambiare rotte
  private router = inject(Router);

  // traccia modalità
  registerMode = signal(false);
  //caricamento in corso
  loading = signal(false);
  //eventuale errore
  error = signal('');

  //username max 50 password max 8
  form = this.fb.nonNullable.group({
    username: ['', [Validators.required, Validators.maxLength(50)]],
    password: ['', [Validators.required, Validators.minLength(8)]],
  });

  //cambia modalità
  toggle() {
    this.registerMode.update(v => !v);
    this.error.set('');
  }

  //controlla eccezzioni
  submit() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const { username, password } = this.form.getRawValue();
    this.loading.set(true);
    this.error.set('');

    const accedi = () => this.api.login(username, password).subscribe({
      //salva il token, ferma il caricamento e manda alla pagina /rooms
      next: r => {
        this.auth.save(r.token, r.user.id);
        this.loading.set(false);
        this.router.navigate(['/rooms']);
      },
      error: e => this.fail(e),
    });

    //se la modalità è registrazione crea l'utente sul backend e rimani ad ascoltare se ci sono errori
    if (this.registerMode()) {
      this.api.register(username, password).subscribe({ next: accedi, error: e => this.fail(e) });
    } else {
      accedi();
    }
  }

  private fail(e: any) {
    this.loading.set(false);
    this.error.set(
      e.status === 0 ? 'Server non raggiungibile: controlla che Flask sia acceso'
      : e.status === 401 ? 'Username o password errati'
      : e.status === 409 ? 'Username già in uso'
      : (e.error?.error ?? 'Errore imprevisto'));
  }
}
