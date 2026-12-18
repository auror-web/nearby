import { Component, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive } from '@angular/router';
import { ApiService } from '../../services/api';
import { AuthService } from '../../services/auth';

@Component({
  selector: 'app-navbar',
  imports: [RouterLink, RouterLinkActive],
  templateUrl: './navbar.html',
  styleUrl: './navbar.css'
})

//dammi una copia già pronta di questo strumento e mettila in questa variabile
export class Navbar {
  //auth non è private perché serve direttamente dentro il template HTML della Navbar
  auth = inject(AuthService);
  private api = inject(ApiService);
  private router = inject(Router);

  //il menu parte chiuso e torna chiuso dopo il logout
  menuOpen = signal(false);

  logout() {
    const fine = () => {
      this.auth.clear();
      this.menuOpen.set(false);
      this.router.navigate(['/login']);
    };
    // anche se il server non risponde, esco comunque
    this.api.logout().subscribe({ next: fine, error: fine });
  }
}
