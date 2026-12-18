import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

const B = 'http://' + window.location.hostname + ':5000';

// Unico servizio che parla con l'API Flask
@Injectable({ providedIn: 'root' })
export class ApiService {
  //inietta il client HTTP di Angular per fare richieste verso il server
  private http = inject(HttpClient);

  // autenticazione
  login(username: string, password: string) { return this.http.post<any>(B + '/auth/login', { username, password }); }
  register(username: string, password: string) { return this.http.post<any>(B + '/auth/register', { username, password }); }
  logout() { return this.http.post<any>(B + '/auth/logout', {}); }

  // stanze (CRUD)
  getRooms() { return this.http.get<any[]>(B + '/rooms'); }
  getRoom(id: number) { return this.http.get<any>(B + '/rooms/' + id); }
  createRoom(r: any) { return this.http.post<any>(B + '/rooms', r); }
  updateRoom(id: number, r: any) { return this.http.put<any>(B + '/rooms/' + id, r); }
  deleteRoom(id: number) { return this.http.delete<any>(B + '/rooms/' + id); }

  // richieste di accesso
  sendRequest(id: number) { return this.http.post<any>(B + '/rooms/' + id + '/requests', {}); }
  myRequest(id: number) { return this.http.get<any>(B + '/rooms/' + id + '/requests/me'); }
  listRequests(id: number) { return this.http.get<any[]>(B + '/rooms/' + id + '/requests'); }
  decide(reqId: number, status: string) { return this.http.patch<any>(B + '/requests/' + reqId, { status }); }

  // ingresso e uscita
  joinRoom(id: number) { return this.http.post<any>(B + '/rooms/' + id + '/join', {}); }
  leaveRoom(id: number) { return this.http.post<any>(B + '/rooms/' + id + '/leave', {}); }

  // messaggi
  getMessages(id: number) { return this.http.get<any[]>(B + '/rooms/' + id + '/messages'); }
  sendMessage(id: number, body: string) { return this.http.post<any>(B + '/rooms/' + id + '/messages', { body }); }

  // disegni
  getDrawings(id: number) { return this.http.get<any[]>(B + '/rooms/' + id + '/drawings'); }
  uploadDrawing(id: number, blob: Blob) {
    const fd = new FormData();
    fd.append('image', blob, 'disegno.png');
    return this.http.post<any>(B + '/rooms/' + id + '/drawings', fd);
  }
  fileUrl(path: string) { return B + path; }
}
