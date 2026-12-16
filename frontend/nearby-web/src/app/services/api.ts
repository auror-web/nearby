import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

// api.service.ts: TUTTE le chiamate HTTP
const B = 'http://localhost:5000';
@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);

    // api.service.ts: TUTTE le chiamate HTTP

  login(username: string, password: string) { return this.http.post<any>(B + '/auth/login', { username, password }); }
  register(username: string, password: string) { return this.http.post<any>(B + '/auth/register', { username, password }); }
  logout() { return this.http.post<any>(B + '/auth/logout', {}); }
  getRooms() { return this.http.get<any[]>(B + '/rooms'); }
  getRoom(id: number) { return this.http.get<any>(B + '/rooms/' + id); }
  createRoom(r: any) { return this.http.post<any>(B + '/rooms', r); }
  updateRoom(id: number, r: any) { return this.http.put<any>(B + '/rooms/' + id, r); }
  deleteRoom(id: number) { return this.http.delete<any>(B + '/rooms/' + id); }
  sendRequest(id: number) { return this.http.post<any>(B + '/rooms/' + id + '/requests', {}); }
  myRequest(id: number) { return this.http.get<any>(B + '/rooms/' + id + '/requests/me'); }
  listRequests(id: number) { return this.http.get<any[]>(B + '/rooms/' + id + '/requests'); }
  decide(reqId: number, status: string) { return this.http.patch<any>(B + '/requests/' + reqId, { status }); }
  joinRoom(id: number) { return this.http.post<any>(B + '/rooms/' + id + '/join', {}); }
  leaveRoom(id: number) { return this.http.post<any>(B + '/rooms/' + id + '/leave', {}); }
  getMessages(id: number) { return this.http.get<any[]>(B + '/rooms/' + id + '/messages'); }
  sendMessage(id: number, body: string) { return this.http.post<any>(B + '/rooms/' + id + '/messages', { body }); }
  getDrawings(id: number) { return this.http.get<any[]>(B + '/rooms/' + id + '/drawings'); }
  uploadDrawing(id: number, blob: Blob) {
    const fd = new FormData();
    fd.append('image', blob, 'disegno.png');
    return this.http.post<any>(B + '/rooms/' + id + '/drawings', fd);
  }
}