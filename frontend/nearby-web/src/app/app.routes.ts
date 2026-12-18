import { Routes } from '@angular/router';
import { authGuard } from './guards/auth-guard';
import { Login } from './components/login/login';
import { RoomList } from './components/room-list/room-list';
import { RoomDetail } from './components/room-detail/room-detail';
import { RoomForm } from './components/room-form/room-form';
import { RequestsPanel } from './components/requests-panel/requests-panel';
import { NotFound } from './components/not-found/not-found';

//Rotte
export const routes: Routes = [
  { path: '', redirectTo: 'rooms', pathMatch: 'full' },
  { path: 'login', component: Login },
  { path: 'rooms', component: RoomList, canActivate: [authGuard] },
  { path: 'rooms/new', component: RoomForm, canActivate: [authGuard] },   // prima di rooms/:id
  { path: 'rooms/:id', component: RoomDetail, canActivate: [authGuard] },
  { path: 'rooms/:id/edit', component: RoomForm, canActivate: [authGuard] },
  { path: 'rooms/:id/requests', component: RequestsPanel, canActivate: [authGuard] },
  { path: '**', component: NotFound }                                    // sempre per ultima
];
