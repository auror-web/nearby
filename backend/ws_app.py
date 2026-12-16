"""ws_app.py: chat in tempo reale (FastAPI + WebSocket).

Questo servizio NON sostituisce Flask: Flask gestisce login, stanze, richieste e
la cronologia (REST); FastAPI tiene aperte le connessioni WebSocket e fa arrivare
i messaggi agli altri utenti senza ricaricare la pagina.

AVVIO (da backend, con (venv) attivo, e con Flask acceso in un altro terminale):
    uvicorn ws_app:app --port 8000 --reload

COME SI COLLEGA UN CLIENT
    ws://localhost:8000/ws/rooms/<id_stanza>?token=<token del login>
Il token va nell'indirizzo (e non in un'intestazione) perché il WebSocket dei
browser non permette di impostare l'intestazione Authorization.

COSA SI INVIA: un testo JSON  {"body": "ciao a tutti"}
COSA SI RICEVE: il messaggio salvato  {"id":..., "username":..., "body":..., ...}
"""
import json

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from db import Session
from models import Message
# Le STESSE regole di accesso di Flask: una sola versione, in access.py.
# ✅ ROADMAP 15 (Aurora) "Definire il controllo comune token + membership
#    approvata": spunta quando provi che sia Flask sia questo file le usano.
from access import user_from_token, active_membership
from utils import message_to_dict  # è solo un convertitore: non usa Flask

app = FastAPI()

# Chi è collegato a ogni stanza:  { id_stanza: { connessione: id_utente } }
# Vive in memoria: se riavvii Uvicorn, le connessioni cadono (è normale).
connessioni = {}


# GET /stato: stesso controllo di Flask, per verificare che il servizio sia acceso.
# ✅ ROADMAP 15 (Claudia) "Avviare FastAPI con Uvicorn": spunta quando
#    curl.exe -i http://localhost:8000/stato risponde 200.
@app.get("/stato")
def stato():
    return {"status": "ok"}


async def invia_a_tutti(room_id, payload):
    """Manda il messaggio a tutti i collegati alla stanza.

    Prima di ogni invio ricontrolla che l'utente sia ancora DENTRO la stanza
    (room_members con left_at vuoto). Chi è uscito mentre era collegato viene
    scollegato: è così che "l'uscita chiude l'accesso al WebSocket".
    """
    for ws, user_id in list(connessioni.get(room_id, {}).items()):
        with Session() as s:
            ancora_dentro = active_membership(s, user_id, room_id) is not None
        if not ancora_dentro:
            connessioni[room_id].pop(ws, None)
            await ws.close(code=1008)  # 1008 = violazione di una regola
            continue
        try:
            await ws.send_json(payload)
        except Exception:
            connessioni[room_id].pop(ws, None)  # connessione già caduta


# ✅ ROADMAP 15 (Claudia) "creare il WebSocket della room": questo è l'endpoint.
@app.websocket("/ws/rooms/{room_id}")
async def socket_stanza(websocket: WebSocket, room_id: int, token: str = ""):
    # --- 1. CONTROLLO PRIMA DI ACCETTARE LA CONNESSIONE -------------------
    # ✅ ROADMAP 15 (Claudia) "Verificare token e membership prima di accettare
    #    la connessione". Se manca una delle due cose, la connessione viene
    #    chiusa senza mai essere accettata: il client riceve un rifiuto (403).
    user_id = None
    with Session() as s:
        user = user_from_token(s, token) if token else None
        if user is not None and active_membership(s, user.id, room_id) is not None:
            user_id = user.id
    if user_id is None:
        await websocket.close(code=1008)
        return

    # --- 2. ACCETTO E REGISTRO LA CONNESSIONE -----------------------------
    await websocket.accept()
    connessioni.setdefault(room_id, {})[websocket] = user_id

    # --- 3. ASCOLTO I MESSAGGI --------------------------------------------
    # ✅ ROADMAP 15 (Claudia) "Implementare invio e broadcast dei messaggi;
    #    gestire disconnessione e uscita".
    try:
        while True:
            testo = await websocket.receive_text()
            try:
                dati = json.loads(testo)
            except ValueError:
                dati = None
            body = dati.get("body") if isinstance(dati, dict) else None
            if not isinstance(body, str) or not body.strip() or len(body) > 2000:
                await websocket.send_json(
                    {"error": "body obbligatorio, massimo 2000 caratteri"})
                continue

            # Salvo il messaggio nel database (PERSISTENZA), ma solo se
            # l'utente è ancora dentro la stanza.
            with Session() as s:
                if active_membership(s, user_id, room_id) is None:
                    payload = None
                else:
                    msg = Message(user_id=user_id, room_id=room_id, body=body.strip())
                    s.add(msg)
                    s.commit()
                    payload = message_to_dict(msg)

            if payload is None:  # è uscito dalla stanza mentre era collegato
                await websocket.close(code=1008)
                break
            await invia_a_tutti(room_id, payload)  # BROADCAST

    except WebSocketDisconnect:
        pass  # il client ha chiuso la connessione: non è un errore
    finally:
        # In ogni caso, tolgo questa connessione dall'elenco.
        connessioni.get(room_id, {}).pop(websocket, None)
