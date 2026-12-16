import os
import secrets
import uuid
from functools import wraps

from flask import Flask, g, jsonify, request
from flask_cors import CORS
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from access import active_membership, user_from_token
from db import Session
from models import Drawing, JoinRequest, Message, Room, RoomMember, Status, User
from utils import message_to_dict

# Creo l'app
app = Flask(__name__)

# Attivo il CORS
CORS(app)

# Cartella dei disegni PNG (nel database si salva solo il percorso) e limite di 2 MB
UPLOAD_DIR = os.path.join(app.static_folder, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


# ---------- utilità ----------

def error(message, status):
    return jsonify(error=message), status


def json_body():
    """Ritorna il corpo JSON come dict, oppure None se non è valido."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def iso(value):
    return value.isoformat() if value else None


def room_to_dict(room):
    return {
        "id": room.id,
        "name": room.name,
        "capacity": room.capacity,
        "owner_id": room.owner_id,
        "created_at": iso(room.created_at),
    }


def join_request_to_dict(jr):
    return {
        "id": jr.id,
        "user_id": jr.user_id,
        "username": jr.user.username,
        "room_id": jr.room_id,
        "status": jr.status.value,  # Status è un Enum: nel JSON serve la stringa
        "created_at": iso(jr.created_at),
        "decided_at": iso(jr.decided_at),
    }


def drawing_to_dict(d):
    return {
        "id": d.id,
        "user_id": d.user_id,
        "username": d.user.username,
        "room_id": d.room_id,
        "file_path": d.file_path,
        "url": "/" + d.file_path,  # Flask serve static/ da solo
        "created_at": iso(d.created_at),
    }


def require_auth(f):
    """Richiede 'Authorization: Bearer <token>' e salva l'id utente in g.user_id."""

    @wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return error("token mancante", 401)
        token = header[len("Bearer "):].strip()
        if not token:
            return error("token mancante", 401)
        with Session() as s:
            user = user_from_token(s, token)  # regola condivisa con ws_app.py
            if user is None:
                return error("token non valido", 401)
            g.user_id = user.id
        return f(*args, **kwargs)

    return wrapper


def room_for_member(s, room_id):
    """Ritorna (room, None) se l'utente loggato è dentro la room (proprietario o
    membro approvato); altrimenti (None, risposta di errore 404 o 403)."""
    room = s.get(Room, room_id)
    if room is None:
        return None, error("room non trovata", 404)
    if active_membership(s, g.user_id, room_id) is None:  # regola condivisa con ws_app.py
        return None, error("non sei dentro questa room", 403)
    return room, None


# ---------- errori in JSON ----------

@app.errorhandler(404)
def non_trovato(_):
    return error("risorsa non trovata", 404)


@app.errorhandler(405)
def metodo_non_consentito(_):
    return error("metodo non consentito", 405)


@app.errorhandler(413)
def troppo_grande(_):
    return error("file troppo grande (massimo 2 MB)", 413)


# ---------- stato del server ----------

# /stato e /health sono la stessa rotta
@app.get("/stato")
@app.get("/health")
def stato():
    try:
        with Session() as s:
            s.execute(text("SELECT 1"))
        return jsonify(status="ok"), 200
    except Exception:
        return jsonify(status="error", detail="database non raggiungibile"), 503


# ---------- autenticazione ----------

# Registrazione
@app.post("/auth/register")
def register():
    data = json_body()
    if data is None:
        return error("corpo JSON non valido", 400)

    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return error("username e password sono obbligatori", 400)
    username = username.strip()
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
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            return error("username già in uso", 409)
        return jsonify(id=user.id, username=user.username), 201


# Login: restituisce un token da usare come "Authorization: Bearer <token>"
@app.post("/auth/login")
def login():
    data = json_body()
    if data is None:
        return error("corpo JSON non valido", 400)

    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return error("username e password sono obbligatori", 400)

    with Session() as s:
        user = s.scalar(select(User).where(User.username == username.strip()))
        if user is None or not check_password_hash(user.password_hash, password):
            return error("credenziali non valide", 401)

        token = secrets.token_hex(32)  # 64 caratteri, come users.token
        user.token = token
        user_id, user_name = user.id, user.username
        s.commit()
        return jsonify(token=token, user={"id": user_id, "username": user_name}), 200


# Logout: invalida il token (le chiamate successive con quel token danno 401)
@app.post("/auth/logout")
@require_auth
def logout():
    with Session() as s:
        user = s.get(User, g.user_id)
        user.token = None
        s.commit()
    return jsonify(message="logout effettuato"), 200


# ---------- room ----------

# Creazione di una room (l'utente loggato ne diventa il proprietario)
@app.post("/rooms")
@require_auth
def create_room():
    data = json_body()
    if data is None:
        return error("corpo JSON non valido", 400)

    name = data.get("name")
    capacity = data.get("capacity", 10)
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        return error("name obbligatorio, massimo 100 caratteri", 400)
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        return error("capacity deve essere un intero maggiore di 0", 400)

    with Session() as s:
        room = Room(owner_id=g.user_id, name=name.strip(), capacity=capacity)
        s.add(room)
        s.commit()
        payload = room_to_dict(room)
        return jsonify(payload), 201


# Elenco delle room
@app.get("/rooms")
@require_auth
def list_rooms():
    with Session() as s:
        rooms = s.scalars(select(Room).order_by(Room.id)).all()
        return jsonify([room_to_dict(r) for r in rooms]), 200


# Ingresso: dettaglio della room, solo per proprietario e membri approvati
@app.get("/rooms/<int:room_id>")
@require_auth
def room_detail(room_id):
    with Session() as s:
        room, err = room_for_member(s, room_id)
        if err:
            return err
        payload = room_to_dict(room)
        payload["is_owner"] = room.owner_id == g.user_id
        return jsonify(payload), 200


# Rientro in una room dopo essere uscito (serve una richiesta già APPROVED)
@app.post("/rooms/<int:room_id>/join")
@require_auth
def join_room_again(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("room non trovata", 404)
        if active_membership(s, g.user_id, room_id) is not None:
            return jsonify(message="sei già dentro la room"), 200

        jr = s.scalar(
            select(JoinRequest).where(
                JoinRequest.room_id == room_id,
                JoinRequest.user_id == g.user_id,
            )
        )
        if jr is None or jr.status != Status.APPROVED:
            return error("serve una richiesta di accesso approvata", 403)

        s.add(RoomMember(user_id=g.user_id, room_id=room_id))  # nuova riga: la cronologia resta
        s.commit()
        return jsonify(message="sei rientrato nella room"), 201


# Uscita: la membership non si cancella, si valorizza left_at
@app.post("/rooms/<int:room_id>/leave")
@require_auth
def leave_room(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("room non trovata", 404)
        if room.owner_id == g.user_id:
            return error("il proprietario non può uscire dalla propria room", 409)

        member = s.scalar(
            select(RoomMember).where(
                RoomMember.user_id == g.user_id,
                RoomMember.room_id == room_id,
                RoomMember.left_at.is_(None),
            )
        )
        if member is None:
            return error("non sei dentro questa room", 409)

        member.left_at = func.now()
        s.commit()
        return jsonify(message="sei uscito dalla room"), 200


# ---------- richieste di accesso ----------

# Invio di una richiesta di accesso (stato iniziale PENDING)
@app.post("/rooms/<int:room_id>/requests")
@require_auth
def create_join_request(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("room non trovata", 404)
        if room.owner_id == g.user_id:
            return error("sei già il proprietario di questa room", 409)

        jr = JoinRequest(user_id=g.user_id, room_id=room_id, status=Status.PENDING)
        s.add(jr)
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            return error("richiesta già inviata per questa room", 409)
        return jsonify(join_request_to_dict(jr)), 201


# Lettura dello stato della propria richiesta
@app.get("/rooms/<int:room_id>/requests/me")
@require_auth
def my_join_request(room_id):
    with Session() as s:
        jr = s.scalar(
            select(JoinRequest).where(
                JoinRequest.room_id == room_id,
                JoinRequest.user_id == g.user_id,
            )
        )
        if jr is None:
            return error("nessuna richiesta per questa room", 404)
        return jsonify(join_request_to_dict(jr)), 200


# Elenco delle richieste di una room (solo proprietario), filtro opzionale ?status=PENDING
@app.get("/rooms/<int:room_id>/requests")
@require_auth
def list_join_requests(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("room non trovata", 404)
        if room.owner_id != g.user_id:
            return error("solo il proprietario può vedere le richieste", 403)

        stmt = select(JoinRequest).where(JoinRequest.room_id == room_id).order_by(JoinRequest.id)
        status = request.args.get("status")
        if status:
            if status.upper() not in Status.__members__:
                return error("status deve essere PENDING, APPROVED o REJECTED", 400)
            stmt = stmt.where(JoinRequest.status == Status[status.upper()])
        richieste = s.scalars(stmt).all()
        return jsonify([join_request_to_dict(jr) for jr in richieste]), 200


# Approvazione o rifiuto (solo proprietario). Se approvata, crea la membership.
@app.patch("/requests/<int:request_id>")
@require_auth
def decide_join_request(request_id):
    data = json_body()
    if data is None:
        return error("corpo JSON non valido", 400)

    decision = data.get("status")
    if decision not in ("APPROVED", "REJECTED"):
        return error("status deve essere APPROVED o REJECTED", 400)

    with Session() as s:
        jr = s.get(JoinRequest, request_id)
        if jr is None:
            return error("richiesta non trovata", 404)
        room = s.get(Room, jr.room_id)
        if room.owner_id != g.user_id:
            return error("solo il proprietario può decidere", 403)
        if jr.status != Status.PENDING:
            return error("richiesta già decisa", 409)

        jr.status = Status[decision]
        jr.decided_at = func.now()
        if jr.status == Status.APPROVED:
            s.add(RoomMember(user_id=jr.user_id, room_id=jr.room_id))
        s.commit()
        return jsonify(join_request_to_dict(jr)), 200


# ---------- messaggi ----------

# Cronologia (solo membri): gli ultimi ?limit messaggi (default 50, massimo 200), dal più vecchio
@app.get("/rooms/<int:room_id>/messages")
@require_auth
def list_messages(room_id):
    limit = request.args.get("limit", default=50, type=int)
    limit = max(1, min(limit, 200))
    with Session() as s:
        room, err = room_for_member(s, room_id)
        if err:
            return err
        messaggi = s.scalars(
            select(Message).where(Message.room_id == room_id).order_by(Message.id.desc()).limit(limit)
        ).all()
        return jsonify([message_to_dict(m) for m in reversed(messaggi)]), 200


# Invio di un messaggio via REST (solo membri). Il realtime passa da ws_app.py.
@app.post("/rooms/<int:room_id>/messages")
@require_auth
def create_message(room_id):
    data = json_body()
    if data is None:
        return error("corpo JSON non valido", 400)
    body = data.get("body")
    if not isinstance(body, str) or not body.strip() or len(body) > 2000:
        return error("body obbligatorio, massimo 2000 caratteri", 400)

    with Session() as s:
        room, err = room_for_member(s, room_id)
        if err:
            return err
        msg = Message(user_id=g.user_id, room_id=room_id, body=body.strip())
        s.add(msg)
        s.commit()
        payload = message_to_dict(msg)
        return jsonify(payload), 201


# ---------- disegni ----------

# Upload di un disegno PNG (multipart/form-data, campo "image"), solo membri
@app.post("/rooms/<int:room_id>/drawings")
@require_auth
def upload_drawing(room_id):
    with Session() as s:
        room, err = room_for_member(s, room_id)
        if err:
            return err

        file = request.files.get("image")
        if file is None:
            return error("manca il file nel campo 'image' (multipart/form-data)", 400)
        data = file.read()
        if not data.startswith(PNG_SIGNATURE):
            return error("il file deve essere un PNG", 400)

        nome = f"{uuid.uuid4().hex}.png"  # nome univoco: il nome originale non si usa mai
        percorso = os.path.join(UPLOAD_DIR, nome)
        with open(percorso, "wb") as f:
            f.write(data)

        drawing = Drawing(user_id=g.user_id, room_id=room_id, file_path=f"static/uploads/{nome}")
        s.add(drawing)
        try:
            s.commit()
        except Exception:
            s.rollback()
            os.remove(percorso)  # niente file orfani se il database rifiuta il record
            raise
        payload = drawing_to_dict(drawing)
        return jsonify(payload), 201


# Elenco dei disegni inviati nella room (solo membri)
@app.get("/rooms/<int:room_id>/drawings")
@require_auth
def list_drawings(room_id):
    with Session() as s:
        room, err = room_for_member(s, room_id)
        if err:
            return err
        disegni = s.scalars(
            select(Drawing).where(Drawing.room_id == room_id).order_by(Drawing.id)
        ).all()
        return jsonify([drawing_to_dict(d) for d in disegni]), 200


# Avvio il server
if __name__ == "__main__":
    app.run(port=5000, debug=True)
