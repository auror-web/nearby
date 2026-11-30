# Nearby

Nearby è un progetto universitario finalizzato alla realizzazione di un'applicazione di messaggistica che consente agli utenti di comunicare all'interno di stanze virtuali, con un sistema di accesso regolato dal proprietario della stanza.

L'idea si ispira alla semplicità della comunicazione locale, permettendo agli utenti di creare stanze, richiedere l'accesso e interagire con gli altri membri attraverso una chat in tempo reale.

<text color="secondary">Il progetto è attualmente in fase di sviluppo.</text>

## Obiettivi

- Realizzare un sistema di autenticazione degli utenti.
- Consultazione delle stanze disponibili.
- Creazione e gestione delle stanze.
- Richiesta e approvazione degli accessi.
- Chat in tempo reale.
- Gestione degli utenti e delle autorizzazioni.
- Realizzare interfacce per Web e dispositivi mobili.

## Funzionalità previste

- Registrazione e login: creazione di un account e autenticazione.
- Gestione stanze: creazione e visualizzazione delle stanze disponibili.
- Richiesta di accesso: gli utenti possono richiedere di entrare in una stanza.
- Gestione delle richieste: il proprietario della stanza può approvare o rifiutare le richieste.
- Chat in tempo reale: comunicazione tra gli utenti autorizzati.

## Architettura

### Backend
- Flask — API REST
- FastAPI — comunicazione realtime tramite WebSocket
- SQLAlchemy — ORM per la gestione e l'interazione con il database.

### Frontend
- React — client web
- Angular + TypeScript — pannello amministrativo
- Flutter + Dart — applicazione multipiattaforma

### Database
- MySQL: gestione e persistenza dei dati.
- MySQL Workbench: progettazione e gestione del database.

## Struttura
- `database/` — script SQL per la creazione e la popolazione del database.
- `backend/` — servizi backend Flask e FastAPI.
- `frontend/` — applicazioni client React, Angular e Flutter.
- `tests/` — test del progetto.

## Collaboratori

- Aurora
- Claudia

## Stato del progetto

Il progetto è attualmente nella fase di organizzazione dell'ambiente di sviluppo e preparazione alla realizzazione.