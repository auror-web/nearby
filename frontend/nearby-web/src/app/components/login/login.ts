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
export class Login {
  private fb = inject(FormBuilder);
  private api = inject(ApiService);
  private auth = inject(AuthService);
  private router = inject(Router);

  registerMode = signal(false);
  loading = signal(false);
  error = signal('');

  form = this.fb.nonNullable.group({
    username: ['', [Validators.required, Validators.maxLength(50)]],
    password: ['', [Validators.required, Validators.minLength(8)]],
  });

  toggle() {
    this.registerMode.update(v => !v);
    this.error.set('');
  }

  submit() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const { username, password } = this.form.getRawValue();
    this.loading.set(true);
    this.error.set('');

    const accedi = () => this.api.login(username, password).subscribe({
      next: r => {
        this.auth.save(r.token, r.user.id);
        this.loading.set(false);
        this.router.navigate(['/rooms']);
      },
      error: e => this.fail(e),
    });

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
