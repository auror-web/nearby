#LIBRERIE
#Aggiungo func per chiedere al db di utilizzare data e ora correnti, e altre classi da models
import os
import secrets
from functools import wraps

from flask import Flask, jsonify, request, g
from flask_cors import CORS
from sqlalchemy import select, text, func, delete
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

from db import Session
from models import User, Room, JoinRequest, RoomMember, Status, Message, Drawing


#ALTRI FILE
#Mi importo i file dove ho ,esso le funzioni di supporto
from utils import (error, json_body, room_to_dict, join_request_to_dict, message_to_dict)
from access import (active_membership, count_active)



#AVVIO APP
#Attivo Flask e CORS 
app = Flask(__name__)
#Cosi Angular e Flask saranno connessi
CORS(app)


#BEARER TOKEN
#Controlla il token prima di eseguire la rotta altrimenti Unauthorized
def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
	#Prendo l'heder
        header = request.headers.get("Authorization", "")
	#Inizia con Bearer?
        if not header.startswith("Bearer "):
            return error("token mancante", 401)

	#Mi prendo solo il token
        token = header[len("Bearer "):].strip()
        if not token:
            return error("token mancante", 401)
        with Session() as s:
            user = s.scalar(select(User).where(User.token == token))
            if user is None:
                return error("token non valido", 401)
	#savlo l'id 
            g.user_id = user.id
        return f(*args, **kwargs)
    return wrapper
#Viene poi richiamata in /rooms 


#Route /stato con GET: Se il db funziona restituisce ok
#Connetiti al db se funziona dimmi ok
@app.get("/stato")
def stato():
    with Session() as s:
        s.execute(text("SELECT 1"))
    return jsonify(status="ok")


#Route /auth/register con POST: Registra l’utente
@app.post("/auth/register")
def register():
	#Prendo il Json
    data = json_body()
	#Controllo che non sia vuoto
    if data is None:
        return error("corpo JSON non valido", 400)

	#Mi prendo userame e password
    username = data.get("username")
    password = data.get("password")
	
	#Se non sono stringhe ...
    if not isinstance(username, str) or not isinstance(password, str):
        return error("username e password sono obbligatori", 400)
    username = username.strip()
	#Se non sono nei limiti di lungezza..
    if not username or len(username) > 50:
        return error("username obbligatorio, massimo 50 caratteri", 400)
    if len(password) < 8:
        return error("la password deve avere almeno 8 caratteri", 400)


    with Session() as s:
        user = User(
            username=username,
            password_hash=generate_password_hash(password),
        )
        s.add(user)
	#Provo a salvare
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            return error("username già in uso", 409)
        user_id, user_name = user.id, user.username
        return jsonify(id=user.id, username=user.username), 201


#Route /auth/login con POST: Effettua il login
@app.post("/auth/login")
def login():
	#Prendo il Json
    data = json_body()
	#Controllo se è nullo
    if data is None:
        return error("corpo JSON non valido", 400)

    username = data.get("username")
    password = data.get("password")
	#Controllo che l'utente li ha inseriti
    if not isinstance(username, str) or not isinstance(password, str):
        return error("username e password sono obbligatori", 400)

    with Session() as s:
        user = s.scalar(select(User).where(User.username == username.strip()))
	#Se l'utente non esiste o la password non è corretta 401
        if user is None or not check_password_hash(user.password_hash, password):
            return error("credenziali non valide", 401)

#Se va tutto bene generiamo il token formato esadecimale partendo da 32 byte casuali quindi 64 caratteri 
        token = secrets.token_hex(32)
        user.token = token
        user_id, user_name = user.id, user.username
        s.commit()
        return jsonify(token=token, user={"id": user_id, "username": user_name}), 200



#Route /auth/logout con POST: Effettua il logout
@app.post("/auth/logout")
#Controllo il token
@require_auth
def logout():
    with Session() as s:
	#Prendo l'utente che ha quell'id e gli annullo il token
        user = s.get(User, g.user_id)
        user.token = None
        s.commit()
    return jsonify(message="logout effettuato"), 200



#Route /rooms con POST: Crea una stanza
@app.post("/rooms")
#verifico il token
@require_auth
def create_room():
	#Prendo il Json
    data = json_body()
	#Controllo che non sia nulla
    if data is None:
        return error("corpo JSON non valido", 400)

    name = data.get("name")
    capacity = data.get("capacity", 10) #massimo 10 persone

	#Controlllo che name non è maggiore di 100 o vuoto
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        return error("name obbligatorio, massimo 100 caratteri", 400)

	#controllo che capacity è int è almeno 1
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        return error("capacity deve essere un intero maggiore di 0", 400)

    with Session() as s:
        room = Room(owner_id=g.user_id, name=name.strip(), capacity=capacity)
        s.add(room)
	#invia l'INSERT subito, così room.id esiste, ma senza chiudere
        s.flush()
    #la transazione (se qualcosa fallisce dopo, annulla tutto)

        #il creatore è dentro
        s.add(RoomMember(user_id=g.user_id, room_id=room.id))
        s.commit()
        payload = room_to_dict(room)
        return jsonify(payload), 201

#Route /rooms con GET: Visualizza le stanze
@app.get("/rooms")
#Prendo il token
@require_auth
def list_rooms():
    with Session() as s:
        rooms = s.scalars(select(Room).order_by(Room.id)).all()
        return jsonify([room_to_dict(r) for r in rooms]), 200



#Route /rooms/<int:room_id>/requests con POST: Invio richiesta per entrare nella stanza

@app.post("/rooms/<int:room_id>/requests")
#prendo il token
@require_auth
def send_request(room_id):
    with Session() as s:
	#controllo se la stanza è nulla o l'utente è già mebro
        if s.get(Room, room_id) is None:
            return error("stanza non trovata", 404)
        if active_membership(s, g.user_id, room_id) is not None:
            return error("sei già membro di questa stanza", 409)

        jr = s.scalar(select(JoinRequest).where(
            JoinRequest.user_id == g.user_id, JoinRequest.room_id == room_id))
        if jr is None:
            # prima richiesta: lo stato parte da PENDING (default dello schema)
            jr = JoinRequest(user_id=g.user_id, room_id=room_id)
            s.add(jr)
        elif jr.status == Status.REJECTED:
            # dopo un rifiuto: si riapre la richiesta esistente
            jr.status = Status.PENDING
            jr.created_at = func.now()  # func.now() = ora di MySQL
            jr.decided_at = None
        else:
            # PENDING o APPROVED: non si può rimandare
            return error("richiesta già inviata", 409)
        s.commit()
        return jsonify(join_request_to_dict(jr)), 201

#Route /rooms/<int:room_id>/requests/me con GET: Visualizza la mia richiesta

@app.get("/rooms/<int:room_id>/requests/me")
#prendo il token
@require_auth
def my_request(room_id):
    with Session() as s:
        if s.get(Room, room_id) is None:
            return error("stanza non trovata", 404)
        jr = s.scalar(select(JoinRequest).where(
            JoinRequest.user_id == g.user_id, JoinRequest.room_id == room_id))
        if jr is None:
            return jsonify(status="NOT_REQUESTED"), 200
        return jsonify(status=jr.status.value), 200



#Route /rooms/<int:room_id>/requests" con GET: Visualizza tutte le richieste

@app.get("/rooms/<int:room_id>/requests")
#prendo il token
@require_auth
def list_requests(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if room.owner_id != g.user_id:
            return error("solo il proprietario può vedere le richieste", 403)
        reqs = s.scalars(select(JoinRequest).where(
            JoinRequest.room_id == room_id,
            JoinRequest.status == Status.PENDING)).all()
        return jsonify([join_request_to_dict(r) for r in reqs]), 200


#Route /requests/<int:request_id> con PATCH: Accetta o Rifiuta la richiesta
#PATCH: Modifica parzialmente una risorsa a differenza di put che la modifica totalmente
@app.patch("/requests/<int:request_id>")
@require_auth
def decide_request(request_id):
    data = json_body()
    if data is None or data.get("status") not in ("APPROVED", "REJECTED"):
        return error("status deve essere APPROVED o REJECTED", 400)

    with Session() as s:
        jr = s.get(JoinRequest, request_id)
	
#Controllo se ce se è il proprietario e se è da decidere
        if jr is None:
            return error("richiesta non trovata", 404)
        if jr.room.owner_id != g.user_id:  # jr.room usa la relationship di models.py
            return error("solo il proprietario può decidere", 403)
        if jr.status != Status.PENDING:
            return error("richiesta già decisa", 409)
	
#Se accetta e la stanza non è piena i dati vengono agginti in RoomMeber altrimenti no
        if data["status"] == "APPROVED":
            if count_active(s, jr.room_id) >= jr.room.capacity:
                return error("stanza piena", 409)  # la richiesta resta PENDING
            # SOLO qui nasce la membership
            s.add(RoomMember(user_id=jr.user_id, room_id=jr.room_id))
            jr.status = Status.APPROVED
        else:
            jr.status = Status.REJECTED  # nessuna riga in room_members

        jr.decided_at = func.now()
        s.commit()
        return jsonify(join_request_to_dict(jr)), 200

#/rooms/<int:room_id>/join
#Ingresso alla room
@app.post("/rooms/<int:room_id>/join")
@require_auth
def join_room(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if active_membership(s, g.user_id, room_id) is not None:
            return error("sei già dentro la stanza", 409)

        jr = s.scalar(select(JoinRequest).where(
            JoinRequest.user_id == g.user_id, JoinRequest.room_id == room_id))
        if jr is None or jr.status != Status.APPROVED:
            return error("accesso non approvato", 403)
        if count_active(s, room_id) >= room.capacity:
            return error("stanza piena", 409)

        s.add(RoomMember(user_id=g.user_id, room_id=room_id))
        s.commit()
        return jsonify(message="ingresso effettuato"), 201

#lascia la stanza
#/rooms/<int:room_id>/leave
@app.post("/rooms/<int:room_id>/leave")
@require_auth
def leave_room(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if room.owner_id == g.user_id:
            return error("il proprietario non può uscire dalla propria stanza", 409)
        member = active_membership(s, g.user_id, room_id)
        if member is None:
            return error("non sei dentro la stanza", 409)

        member.left_at = func.now(6)  # now(6) = ora di MySQL con i microsecondi
        s.commit()
        return jsonify(message="uscita effettuata"), 200


#prendi i messaggi
#/rooms/<int:room_id>/leave
@app.get("/rooms/<int:room_id>/messages")
@require_auth
def get_messages(room_id):
    with Session() as s:
        if s.get(Room, room_id) is None:
            return error("stanza non trovata", 404)
        member = active_membership(s, g.user_id, room_id)
        if member is None:
            return error("accesso alla stanza non autorizzato", 403)

        msgs = s.scalars(select(Message).where(
            Message.room_id == room_id,
            Message.created_at > member.joined_at  # solo dopo il mio ingresso
        ).order_by(Message.created_at, Message.id)).all()
        return jsonify([message_to_dict(m) for m in msgs]), 200

#invia i messaggi
#/rooms/<int:room_id>/messages
@app.post("/rooms/<int:room_id>/messages")
@require_auth
def send_message(room_id):
    data = json_body()
    body = data.get("body") if data else None
    if not isinstance(body, str) or not body.strip() or len(body) > 2000:
        return error("body obbligatorio, massimo 2000 caratteri", 400)

    with Session() as s:
        if s.get(Room, room_id) is None:
            return error("stanza non trovata", 404)
        if active_membership(s, g.user_id, room_id) is None:
            return error("accesso alla stanza non autorizzato", 403)

        msg = Message(user_id=g.user_id, room_id=room_id, body=body.strip())
        s.add(msg)
        s.commit()
        return jsonify(message_to_dict(msg)), 201

@app.get("/rooms/<int:room_id>")
@require_auth
def room_detail(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        d = room_to_dict(room)
        d["members_count"] = count_active(s, room_id)
        d["is_owner"] = room.owner_id == g.user_id
        d["is_member"] = active_membership(s, g.user_id, room_id) is not None
        return jsonify(d), 200

@app.put("/rooms/<int:room_id>")
@require_auth
def update_room(room_id):
    data = json_body()
    if data is None:
        return error("corpo JSON non valido", 400)
    name, capacity = data.get("name"), data.get("capacity")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        return error("name obbligatorio, massimo 100 caratteri", 400)
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        return error("capacity deve essere un intero maggiore di 0", 400)
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if room.owner_id != g.user_id:
            return error("solo il proprietario può modificare", 403)
        if capacity < count_active(s, room_id):
            return error("capacity inferiore ai membri presenti", 409)
        room.name, room.capacity = name.strip(), capacity
        s.commit()
        return jsonify(room_to_dict(room)), 200

@app.delete("/rooms/<int:room_id>")
@require_auth
def delete_room(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if room.owner_id != g.user_id:
            return error("solo il proprietario può eliminare", 403)
        files = list(s.scalars(select(Drawing.file_path).where(Drawing.room_id == room_id)))
        for t in (Message, Drawing, RoomMember, JoinRequest):
            s.execute(delete(t).where(t.room_id == room_id))
        s.delete(room)
        s.commit()
    for f in files:
        try:
            os.remove(os.path.join(app.root_path, f))
        except OSError:
            pass
    return jsonify(message="stanza eliminata"), 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)
