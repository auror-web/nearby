import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private _token = signal<string | null>(localStorage.getItem('token'));
  private _userId = signal<number | null>(Number(localStorage.getItem('userId')) || null);

  get token() { return this._token(); }
  get loggedIn() { return !!this._token(); }
  get userId() { return this._userId(); }

  save(token: string, userId: number) {
    localStorage.setItem('token', token);
    localStorage.setItem('userId', String(userId));
    this._token.set(token);
    this._userId.set(userId);
  }

  clear() {
    localStorage.removeItem('token');
    localStorage.removeItem('userId');
    this._token.set(null);
    this._userId.set(null);
  }
}
