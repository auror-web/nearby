import { Injectable } from '@angular/core';

// auth.service.ts: solo il token, nessuna chiamata HTTP
@Injectable({ providedIn: 'root' })
export class AuthService {
  get token() { return localStorage.getItem('token'); }
  get loggedIn() { return !!this.token; }
  save(token: string) { localStorage.setItem('token', token); }
  clear() { localStorage.removeItem('token'); }
}