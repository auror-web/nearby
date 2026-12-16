"""test_api_fino_giorno15.py: controlla le API Flask fino al blocco di Aurora del giorno 15.

COME SI LANCIA (dalla cartella nearby, con (venv) attivo, MySQL acceso):
    python -m pytest tests -v

NON servono i server accesi: il test chiama Flask direttamente (client di prova).
Usa però il TUO database vero: crea utenti e stanze con nomi che iniziano per
"t" + 6 caratteri casuali (es. t3fa9c1_owner) e li CANCELLA a fine test.
Se il test viene interrotto con Ctrl+C, puoi trovare qualche riga rimasta con
quel prefisso.

COME LEGGERE I NOMI DEI TEST
  test_13_...      giorno 13 (Flask, CORS, /stato)
  test_14_...      giorno 14 (autenticazione, room, richieste, decisione)
  test_15_A1_...   giorno 15, task A1: entrare e uscire dalla room
  test_15_A2_...   giorno 15, task A2: persistenza e recupero dei messaggi
  test_15_A3_...   giorno 15, task A3: controllo comune token + membership

I test sono in ordine e condividono uno stato (chi è approvato, chi è uscito...):
NON cambiare l'ordine e non lanciarne uno solo senza i precedenti.
Il WebSocket (task di Claudia) si prova a parte con backend/test_ws.py.
"""
import os
import sys
import uuid

import pytest
from sqlalchemy import delete, select

# Permette di importare i file di backend (app.py, db.py, models.py, ...)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app import app  # noqa: E402
from db import Session  # noqa: E402
from models import (Drawing, JoinRequest, Message, Room, RoomMember,  # noqa: E402
                    User)

PWD = "PasswordSicura123!"


# ======================================================================
# FUNZIONI DI SUPPORTO
# ======================================================================
def chiama(c, metodo, url, utente=None, json=None):
    """Chiama Flask. 'utente' è il ruolo (owner, mem, pen, rej): il token si prende da solo."""
    headers = {}
    if utente:
        headers["Authorization"] = "Bearer " + c["tok"][utente]
    return c["client"].open(url, method=metodo, json=json, headers=headers)


def membri(c, ruolo, room=None):
    """Righe di room_members di quell'utente in quella stanza: [(id, left_at), ...]."""
    with Session() as s:
        return s.execute(select(RoomMember.id, RoomMember.left_at).where(
            RoomMember.user_id == c["ids"][ruolo],
            RoomMember.room_id == (room or c["room"]))).all()


def attive(righe):
    return [r for r in righe if r[1] is None]


def nuovo_utente(c, nome):
    """Registra e fa il login di un utente nuovo. Restituisce (id, token)."""
    username = c["prefix"] + nome
    r = c["client"].post("/auth/register", json={"username": username, "password": PWD})
    assert r.status_code == 201, f"registrazione di {username}: {r.status_code} {r.get_json()}"
    r = c["client"].post("/auth/login", json={"username": username, "password": PWD})
    assert r.status_code == 200, f"login di {username}: {r.status_code} {r.get_json()}"
    return r.get_json()["user"]["id"], r.get_json()["token"]


def pulisci(prefix):
    """Cancella tutto quello che ha creato il test, nell'ordine giusto per le chiavi esterne."""
    with Session() as s:
        ids = list(s.scalars(select(User.id).where(
            User.username.startswith(prefix, autoescape=True))))
        if not ids:
            return
        stanze = list(s.scalars(select(Room.id).where(Room.owner_id.in_(ids))))
        s.execute(delete(Message).where(
            Message.room_id.in_(stanze) | Message.user_id.in_(ids)))
        s.execute(delete(Drawing).where(
            Drawing.room_id.in_(stanze) | Drawing.user_id.in_(ids)))
        s.execute(delete(RoomMember).where(
            RoomMember.room_id.in_(stanze) | RoomMember.user_id.in_(ids)))
        s.execute(delete(JoinRequest).where(
            JoinRequest.room_id.in_(stanze) | JoinRequest.user_id.in_(ids)))
        s.execute(delete(Room).where(Room.id.in_(stanze)))
        s.execute(delete(User).where(User.id.in_(ids)))
        s.commit()


@pytest.fixture(scope="module")
def ctx():
    """Prepara 4 utenti (owner, mem, pen, rej) e una stanza di owner; a fine test pulisce."""
    app.config["TESTING"] = True  # un errore interno mostra il traceback invece di un 500 muto
    prefix = f"t{uuid.uuid4().hex[:6]}_"
    c = {"client": app.test_client(), "prefix": prefix, "tok": {}, "ids": {}}
    for ruolo in ("owner", "mem", "pen", "rej"):
        c["ids"][ruolo], c["tok"][ruolo] = nuovo_utente(c, ruolo)
    r = chiama(c, "POST", "/rooms", "owner", {"name": "Stanza test", "capacity": 5})
    assert r.status_code == 201, f"creazione stanza di prova: {r.status_code} {r.get_json()}"
    c["room"] = r.get_json()["id"]
    c["req"] = {}
    yield c
    pulisci(prefix)


# ======================================================================
# PREPARAZIONE: ci sono tutte le route e le funzioni di supporto?
# ======================================================================
ROUTE_ATTESE = [
    ("/stato", "GET"),
    ("/auth/register", "POST"), ("/auth/login", "POST"), ("/auth/logout", "POST"),
    ("/rooms", "POST"), ("/rooms", "GET"),
    ("/rooms/<int:room_id>/requests", "POST"),
    ("/rooms/<int:room_id>/requests", "GET"),
    ("/rooms/<int:room_id>/requests/me", "GET"),
    ("/requests/<int:request_id>", "PATCH"),
    ("/rooms/<int:room_id>/join", "POST"),
    ("/rooms/<int:room_id>/leave", "POST"),
    ("/rooms/<int:room_id>/messages", "GET"),
    ("/rooms/<int:room_id>/messages", "POST"),
]


def test_00_route_presenti():
    """Se fallisce, ti dice quali route mancano in app.py."""
    presenti = {(r.rule, m) for r in app.url_map.iter_rules() for m in r.methods}
    mancanti = [f"{m} {rule}" for rule, m in ROUTE_ATTESE if (rule, m) not in presenti]
    assert not mancanti, "Route mancanti in app.py: " + ", ".join(mancanti)


def test_00_funzioni_di_supporto_presenti():
    """Se fallisce, ti dice cosa manca in access.py o utils.py."""
    import access
    import utils
    attese = {
        access: ["user_from_token", "active_membership", "count_active"],
        utils: ["error", "json_body", "room_to_dict", "join_request_to_dict",
                "message_to_dict"],
    }
    mancanti = [f"{modulo.__name__}.{nome}" for modulo, nomi in attese.items()
                for nome in nomi if not hasattr(modulo, nome)]
    assert not mancanti, "Funzioni mancanti: " + ", ".join(mancanti)


# ======================================================================
# GIORNO 13: Flask, CORS, /stato
# ======================================================================
def test_13_stato_200_json(ctx):
    r = chiama(ctx, "GET", "/stato")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_13_cors_attivo(ctx):
    r = ctx["client"].get("/stato", headers={"Origin": "http://localhost:4200"})
    assert "Access-Control-Allow-Origin" in r.headers, "CORS non attivo: manca CORS(app)"


def test_13_indirizzo_inesistente_404(ctx):
    assert chiama(ctx, "GET", "/xyz").status_code == 404


# ======================================================================
# GIORNO 14: registrazione, login, Bearer, logout
# ======================================================================
def test_14_registrazione_201_e_password_in_hash(ctx):
    uid, _ = nuovo_utente(ctx, "reg")
    with Session() as s:
        h = s.get(User, uid).password_hash
    assert h != PWD and PWD not in h, "la password è salvata in chiaro"
    assert len(h) > 50, "password_hash troppo corto: non sembra un hash"


def test_14_registrazione_username_duplicato_409(ctx):
    r = ctx["client"].post("/auth/register", json={
        "username": ctx["prefix"] + "owner", "password": PWD})
    assert r.status_code == 409


def test_14_registrazione_password_corta_400(ctx):
    r = ctx["client"].post("/auth/register", json={
        "username": ctx["prefix"] + "corta", "password": "abc"})
    assert r.status_code == 400


def test_14_registrazione_senza_json_400(ctx):
    r = ctx["client"].post("/auth/register", data="non json", content_type="text/plain")
    assert r.status_code == 400
    r = ctx["client"].post("/auth/register", json={"username": ctx["prefix"] + "x"})
    assert r.status_code == 400, "manca la password: deve essere 400"


def test_14_login_200_token_di_64_caratteri_salvato(ctx):
    uid, token = nuovo_utente(ctx, "log")
    assert len(token) == 64
    with Session() as s:
        assert s.get(User, uid).token == token, "il token non è salvato in users.token"


def test_14_login_password_sbagliata_401(ctx):
    r = ctx["client"].post("/auth/login", json={
        "username": ctx["prefix"] + "owner", "password": "sbagliata123"})
    assert r.status_code == 401


def test_14_login_utente_inesistente_401(ctx):
    r = ctx["client"].post("/auth/login", json={
        "username": ctx["prefix"] + "nessuno", "password": PWD})
    assert r.status_code == 401


def test_14_bearer_senza_token_o_token_falso_401(ctx):
    assert chiama(ctx, "GET", "/rooms").status_code == 401
    for header in ("Token abc", "Bearer ", "Bearer token-inventato"):
        r = ctx["client"].get("/rooms", headers={"Authorization": header})
        assert r.status_code == 401, f"con l'header {header!r} doveva essere 401"


# ======================================================================
# GIORNO 14: room
# ======================================================================
def test_14_creazione_room_201_e_proprietario_dentro(ctx):
    r = chiama(ctx, "POST", "/rooms", "owner", {"name": "Seconda stanza", "capacity": 3})
    assert r.status_code == 201
    dati = r.get_json()
    assert dati["owner_id"] == ctx["ids"]["owner"]
    assert dati["capacity"] == 3
    # il proprietario deve avere una riga ATTIVA in room_members (anche nella stanza del fixture)
    for stanza in (dati["id"], ctx["room"]):
        assert len(attive(membri(ctx, "owner", stanza))) == 1, (
            "il proprietario non è in room_members: in create_room, dopo s.flush(), "
            "aggiungi RoomMember(user_id=g.user_id, room_id=room.id)")


def test_14_creazione_room_dati_non_validi_400(ctx):
    for corpo in ({"capacity": 5}, {"name": "x", "capacity": 0}, {"name": "x", "capacity": True},
                  {"name": "x", "capacity": "10"}, {"name": "n" * 101}, {"name": "   "}):
        r = chiama(ctx, "POST", "/rooms", "owner", corpo)
        assert r.status_code == 400, f"con {corpo} doveva essere 400, è {r.status_code}"


def test_14_creazione_room_senza_token_401(ctx):
    assert chiama(ctx, "POST", "/rooms", json={"name": "x"}).status_code == 401


def test_14_lista_room_200_contiene_la_stanza(ctx):
    r = chiama(ctx, "GET", "/rooms", "mem")
    assert r.status_code == 200
    assert ctx["room"] in [x["id"] for x in r.get_json()]


# ======================================================================
# GIORNO 14: richieste di accesso e decisione
# ======================================================================
def test_14_stato_non_richiesta(ctx):
    r = chiama(ctx, "GET", f"/rooms/{ctx['room']}/requests/me", "pen")
    assert r.status_code == 200 and r.get_json()["status"] == "NOT_REQUESTED"


def test_14_richiesta_201_pending(ctx):
    for ruolo in ("mem", "pen", "rej"):
        r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/requests", ruolo)
        assert r.status_code == 201, f"{ruolo}: {r.status_code} {r.get_json()}"
        assert r.get_json()["status"] == "PENDING"
        ctx["req"][ruolo] = r.get_json()["id"]


def test_14_richiesta_duplicata_409(ctx):
    r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/requests", "mem")
    assert r.status_code == 409


def test_14_richiesta_stanza_inesistente_404(ctx):
    assert chiama(ctx, "POST", "/rooms/999999999/requests", "mem").status_code == 404
    assert chiama(ctx, "GET", "/rooms/999999999/requests/me", "mem").status_code == 404


def test_14_stato_richiesta_pending(ctx):
    r = chiama(ctx, "GET", f"/rooms/{ctx['room']}/requests/me", "mem")
    assert r.get_json()["status"] == "PENDING"


def test_14_solo_il_proprietario_vede_le_richieste(ctx):
    r = chiama(ctx, "GET", f"/rooms/{ctx['room']}/requests", "owner")
    assert r.status_code == 200
    assert {x["user_id"] for x in r.get_json()} == {
        ctx["ids"]["mem"], ctx["ids"]["pen"], ctx["ids"]["rej"]}
    assert chiama(ctx, "GET", f"/rooms/{ctx['room']}/requests", "mem").status_code == 403


def test_14_decisione_di_un_non_proprietario_403(ctx):
    r = chiama(ctx, "PATCH", f"/requests/{ctx['req']['mem']}", "mem", {"status": "APPROVED"})
    assert r.status_code == 403
    assert membri(ctx, "mem") == [], "un non proprietario ha creato una membership!"


def test_14_decisione_con_stato_non_valido_400(ctx):
    for corpo in ({"status": "BOH"}, {"status": "PENDING"}, {}):
        r = chiama(ctx, "PATCH", f"/requests/{ctx['req']['mem']}", "owner", corpo)
        assert r.status_code == 400, f"con {corpo} doveva essere 400"
    assert chiama(ctx, "PATCH", "/requests/999999999", "owner",
                  {"status": "APPROVED"}).status_code == 404


def test_14_approvazione_crea_la_membership(ctx):
    r = chiama(ctx, "PATCH", f"/requests/{ctx['req']['mem']}", "owner", {"status": "APPROVED"})
    assert r.status_code == 200 and r.get_json()["status"] == "APPROVED"
    assert r.get_json()["decided_at"] is not None
    assert len(attive(membri(ctx, "mem"))) == 1, "APPROVED deve creare UNA riga in room_members"
    assert membri(ctx, "pen") == [], "pen è ancora PENDING: niente membership"


def test_14_seconda_decisione_409(ctx):
    r = chiama(ctx, "PATCH", f"/requests/{ctx['req']['mem']}", "owner", {"status": "REJECTED"})
    assert r.status_code == 409


def test_14_rifiuto_non_crea_membership(ctx):
    r = chiama(ctx, "PATCH", f"/requests/{ctx['req']['rej']}", "owner", {"status": "REJECTED"})
    assert r.status_code == 200 and r.get_json()["status"] == "REJECTED"
    assert membri(ctx, "rej") == [], "REJECTED non deve creare una membership"
    r = chiama(ctx, "GET", f"/rooms/{ctx['room']}/requests/me", "rej")
    assert r.get_json()["status"] == "REJECTED"


def test_14_chi_e_gia_membro_non_puo_richiedere_409(ctx):
    r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/requests", "mem")
    assert r.status_code == 409


def test_14_stanza_piena_409_e_richiesta_resta_pending(ctx):
    r = chiama(ctx, "POST", "/rooms", "owner", {"name": "Piccola", "capacity": 1})
    piccola = r.get_json()["id"]  # il proprietario occupa già l'unico posto
    r = chiama(ctx, "POST", f"/rooms/{piccola}/requests", "pen")
    rid = r.get_json()["id"]
    r = chiama(ctx, "PATCH", f"/requests/{rid}", "owner", {"status": "APPROVED"})
    assert r.status_code == 409, (
        "stanza piena: il proprietario deve contare nella capienza "
        "(serve la riga in room_members creata da create_room)")
    r = chiama(ctx, "GET", f"/rooms/{piccola}/requests/me", "pen")
    assert r.get_json()["status"] == "PENDING"


def test_14_dopo_un_rifiuto_si_puo_riprovare(ctx):
    r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/requests", "rej")
    assert r.status_code == 201
    assert r.get_json()["status"] == "PENDING"
    assert r.get_json()["decided_at"] is None


# ======================================================================
# GIORNO 15 · TASK A1: entrare e uscire
# ======================================================================
def test_15_A1_join_senza_approvazione_403(ctx):
    for ruolo in ("pen", "rej"):  # pen è PENDING, rej è tornato PENDING dopo il rifiuto
        r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/join", ruolo)
        assert r.status_code == 403, f"{ruolo} non approvato: doveva essere 403"
        assert membri(ctx, ruolo) == []


def test_15_A1_join_chi_e_gia_dentro_409(ctx):
    assert chiama(ctx, "POST", f"/rooms/{ctx['room']}/join", "mem").status_code == 409


def test_15_A1_join_e_leave_stanza_inesistente_404(ctx):
    assert chiama(ctx, "POST", "/rooms/999999999/join", "mem").status_code == 404
    assert chiama(ctx, "POST", "/rooms/999999999/leave", "mem").status_code == 404


def test_15_A1_uscita_200_e_la_riga_resta(ctx):
    r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/leave", "mem")
    assert r.status_code == 200
    righe = membri(ctx, "mem")
    assert len(righe) == 1, "l'uscita non deve cancellare la riga di room_members"
    assert righe[0][1] is not None, "left_at deve essere valorizzato"


def test_15_A1_uscita_due_volte_409(ctx):
    assert chiama(ctx, "POST", f"/rooms/{ctx['room']}/leave", "mem").status_code == 409


def test_15_A1_il_proprietario_non_puo_uscire_409(ctx):
    assert chiama(ctx, "POST", f"/rooms/{ctx['room']}/leave", "owner").status_code == 409
    assert len(attive(membri(ctx, "owner"))) == 1


def test_15_A1_rientro_crea_una_riga_nuova(ctx):
    r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/join", "mem")
    assert r.status_code == 201
    righe = membri(ctx, "mem")
    assert len(righe) == 2 and len(attive(righe)) == 1, (
        "il rientro deve creare una riga NUOVA e lasciare quella vecchia con left_at")
    assert chiama(ctx, "POST", f"/rooms/{ctx['room']}/join", "mem").status_code == 409


# ======================================================================
# GIORNO 15 · TASK A2: messaggi
# ======================================================================
def test_15_A2_chi_non_e_dentro_non_legge_ne_scrive_403(ctx):
    stanza = ctx["room"]
    assert chiama(ctx, "GET", f"/rooms/{stanza}/messages", "pen").status_code == 403
    assert chiama(ctx, "POST", f"/rooms/{stanza}/messages", "pen",
                  {"body": "ciao"}).status_code == 403
    assert chiama(ctx, "GET", f"/rooms/{stanza}/messages").status_code == 401
    assert chiama(ctx, "GET", "/rooms/999999999/messages", "mem").status_code == 404


def test_15_A2_invio_201_e_salvato_nel_database(ctx):
    r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/messages", "owner", {"body": "ciao"})
    assert r.status_code == 201
    dati = r.get_json()
    assert dati["body"] == "ciao" and dati["user_id"] == ctx["ids"]["owner"]
    with Session() as s:
        m = s.get(Message, dati["id"])
        assert m is not None and m.room_id == ctx["room"] and m.body == "ciao"


def test_15_A2_invio_dati_non_validi_400(ctx):
    for corpo in ({"body": ""}, {"body": "   "}, {}, {"body": 123}, {"body": "x" * 2001}):
        r = chiama(ctx, "POST", f"/rooms/{ctx['room']}/messages", "owner", corpo)
        assert r.status_code == 400, f"con {str(corpo)[:30]} doveva essere 400"


def test_15_A2_lettura_dei_membri(ctx):
    for ruolo in ("owner", "mem"):  # mem è rientrato PRIMA di "ciao", quindi lo vede
        r = chiama(ctx, "GET", f"/rooms/{ctx['room']}/messages", ruolo)
        assert r.status_code == 200
        corpi = [m["body"] for m in r.get_json()]
        assert "ciao" in corpi, f"{ruolo} non vede il messaggio"
        ids = [m["id"] for m in r.get_json()]
        assert ids == sorted(ids), "i messaggi devono essere in ordine di arrivo"


def test_15_A2_cronologia_riparte_dall_ingresso(ctx):
    stanza = ctx["room"]
    assert chiama(ctx, "POST", f"/rooms/{stanza}/leave", "mem").status_code == 200
    # fuori dalla stanza: né lettura né scrittura
    assert chiama(ctx, "GET", f"/rooms/{stanza}/messages", "mem").status_code == 403
    assert chiama(ctx, "POST", f"/rooms/{stanza}/messages", "mem",
                  {"body": "da fuori"}).status_code == 403
    chiama(ctx, "POST", f"/rooms/{stanza}/messages", "owner", {"body": "mentre sei fuori"})
    assert chiama(ctx, "POST", f"/rooms/{stanza}/join", "mem").status_code == 201
    chiama(ctx, "POST", f"/rooms/{stanza}/messages", "owner", {"body": "dopo il rientro"})
    corpi = [m["body"] for m in chiama(ctx, "GET", f"/rooms/{stanza}/messages", "mem").get_json()]
    assert "dopo il rientro" in corpi
    assert "ciao" not in corpi and "mentre sei fuori" not in corpi, (
        "dopo il rientro la cronologia visibile deve ripartire da joined_at")
    # la cronologia NON è cancellata: il proprietario vede ancora tutto
    corpi_owner = [m["body"] for m in chiama(
        ctx, "GET", f"/rooms/{stanza}/messages", "owner").get_json()]
    assert {"ciao", "mentre sei fuori", "dopo il rientro"} <= set(corpi_owner)


# ======================================================================
# GIORNO 15 · TASK A3: controllo comune token + membership
# ======================================================================
def test_15_A3_funzioni_di_access_py(ctx):
    from access import active_membership, count_active, user_from_token
    with Session() as s:
        assert user_from_token(s, ctx["tok"]["owner"]).id == ctx["ids"]["owner"]
        assert user_from_token(s, "token-inventato") is None
        assert active_membership(s, ctx["ids"]["owner"], ctx["room"]) is not None
        assert active_membership(s, ctx["ids"]["mem"], ctx["room"]) is not None
        assert active_membership(s, ctx["ids"]["pen"], ctx["room"]) is None
        assert active_membership(s, ctx["ids"]["rej"], ctx["room"]) is None
        assert count_active(s, ctx["room"]) == 2  # owner + mem (rientrato)


def test_15_A3_dopo_l_uscita_access_py_dice_non_dentro(ctx):
    from access import active_membership
    assert chiama(ctx, "POST", f"/rooms/{ctx['room']}/leave", "mem").status_code == 200
    with Session() as s:
        assert active_membership(s, ctx["ids"]["mem"], ctx["room"]) is None


# ======================================================================
# GIORNO 14: logout (ultimo, con un utente a parte)
# ======================================================================
def test_14_logout_invalida_il_token(ctx):
    uid, token = nuovo_utente(ctx, "fine")
    c = {**ctx, "tok": {"fine": token}}
    assert chiama(c, "GET", "/rooms", "fine").status_code == 200
    assert chiama(c, "POST", "/auth/logout", "fine").status_code == 200
    assert chiama(c, "GET", "/rooms", "fine").status_code == 401, (
        "dopo il logout il vecchio token deve essere respinto")
    with Session() as s:
        assert s.get(User, uid).token is None
    assert chiama(ctx, "POST", "/auth/logout").status_code == 401
