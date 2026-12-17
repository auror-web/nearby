import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../services/api';
import { AuthService } from '../../services/auth';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule],
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class Login {
  private fb = inject(FormBuilder);
  private api = inject(ApiService);
  private auth = inject(AuthService);
  private router = inject(Router);

  loading = signal(false);
  error = signal('');

  form = this.fb.nonNullable.group({
    username: ['', Validators.required],
    password: ['', [Validators.required, Validators.minLength(8)]]
  });

  accedi() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.loading.set(true);
    this.error.set('');

    const { username, password } = this.form.getRawValue();

    this.api.login(username, password).subscribe({
      next: r => {
        this.auth.save(r.token, r.user.id);
        this.router.navigate(['/rooms']);
      },
      error: e => {
        this.loading.set(false);

        this.error.set(
          e.status === 401
            ? 'Username o password non corretti'
            : e.status === 0
              ? 'Server non raggiungibile: controlla che Flask sia acceso'
              : (e.error?.error ?? 'Errore imprevisto')
        );
      }
    });
  }
}