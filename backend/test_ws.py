"""test_ws.py: prova automatica del giorno 15 (Flask + FastAPI + due client).

PRIMA DI LANCIARLO servono due terminali con i server accesi, da backend:
    python app.py                                   (Flask, porta 5000)
    uvicorn ws_app:app --port 8000                  (FastAPI, porta 8000)
Poi, in un terzo terminale, da backend con (venv) attivo:
    python test_ws.py

Lo script crea una stanza di prova nuova a ogni esecuzione, quindi non dipende
dai dati del seed. Usa gli utenti anna e luca (password demo123, dal seed) e
registra "sara" se non esiste.

Ogni riga stampata comincia con OK oppure ERRORE.
"""
import asyncio
import json
import urllib.error
import urllib.request

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

HTTP = "http://localhost:5000"
WS = "ws://localhost:8000"


def api(metodo, percorso, token=None, corpo=None):
    """Chiama Flask e restituisce (codice HTTP, JSON della risposta)."""
    dati = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(HTTP + percorso, data=dati, method=metodo)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def login(utente, password):
    codice, risposta = api("POST", "/auth/login",
                           corpo={"username": utente, "password": password})
    assert codice == 200, f"login di {utente} fallito: {codice} {risposta}"
    return risposta["token"]


def esito(ok, testo):
    print(("OK      " if ok else "ERRORE  ") + testo)


def prepara():
    """Crea la stanza, fa entrare luca (APPROVED) e lascia sara in attesa (PENDING)."""
    api("POST", "/auth/register",
        corpo={"username": "sara", "password": "PasswordSicura123!"})  # 409 se esiste
    t = {"anna": login("anna", "demo123"),
         "luca": login("luca", "demo123"),
         "sara": login("sara", "PasswordSicura123!")}

    _, stanza = api("POST", "/rooms", t["anna"], {"name": "Test WebSocket", "capacity": 10})
    room = stanza["id"]

    api("POST", f"/rooms/{room}/requests", t["luca"])
    api("POST", f"/rooms/{room}/requests", t["sara"])
    _, pendenti = api("GET", f"/rooms/{room}/requests", t["anna"])
    for r in pendenti:
        if r["username"] == "luca":
            codice, _ = api("PATCH", f"/requests/{r['id']}", t["anna"],
                            {"status": "APPROVED"})
            esito(codice == 200, "anna approva la richiesta di luca")
    return t, room


async def main():
    t, room = prepara()
    url = lambda token: f"{WS}/ws/rooms/{room}?token={token}"

    # 1. Un utente PENDING non entra
    try:
        async with connect(url(t["sara"])):
            esito(False, "sara (PENDING) è entrata nella chat")
    except Exception as e:
        esito(True, f"sara (PENDING) respinta ({type(e).__name__})")

    # 2. Un token inventato non entra
    try:
        async with connect(url("token-inventato")):
            esito(False, "un token inventato è entrato nella chat")
    except Exception as e:
        esito(True, f"token inventato respinto ({type(e).__name__})")

    # 3. Due client approvati: un messaggio di luca arriva ad anna
    async with connect(url(t["anna"])) as anna, connect(url(t["luca"])) as luca:
        esito(True, "anna (proprietaria) e luca (APPROVED) sono entrati")

        await luca.send(json.dumps({"body": "ciao da luca"}))
        # Anna riceve il messaggio di Luca

        ricevuto = json.loads(await asyncio.wait_for(anna.recv(), 5))
        esito(ricevuto.get("body") == "ciao da luca",
              f"anna ha ricevuto in tempo reale: {ricevuto.get('body')!r}")

        # Leggiamo anche la copia ricevuta da Luca
        eco_luca = json.loads(await asyncio.wait_for(luca.recv(), 5))
        esito(eco_luca.get("body") == "ciao da luca",
              "luca ha ricevuto il proprio messaggio")
       
        codice, _ = api("POST", f"/rooms/{room}/leave", t["luca"])
        esito(codice == 200, "luca esce dalla stanza (Flask, 200)")
        await anna.send(json.dumps({"body": "dopo l'uscita di luca"}))
        await asyncio.wait_for(anna.recv(), 5)  # anna riceve il proprio messaggio
        try:
           messaggio = await asyncio.wait_for(luca.recv(), 5)
           esito(False, f"luca ha ricevuto: {messaggio}")
        except ConnectionClosed:
           esito(True, "luca scollegato dopo l'uscita")
    # 6. Dopo l'uscita luca non può più rientrare nel WebSocket
    try:
        async with connect(url(t["luca"])):
            esito(False, "luca è rientrato nel WebSocket dopo l'uscita")
    except Exception as e:
        esito(True, f"luca respinto dopo l'uscita ({type(e).__name__})")


asyncio.run(main())
