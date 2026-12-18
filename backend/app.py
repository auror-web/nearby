import os
import secrets
import uuid
from functools import wraps

from flask import Flask, g, jsonify, request
from flask_cors import CORS
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from access import active_membership, count_active, user_from_token
from db import Session
from models import Drawing, JoinRequest, Message, Room, RoomMember, Status, User
from utils import (
    error,
    join_request_to_dict,
    json_body,
    message_to_dict,
    room_to_dict,
)

app = Flask(__name__)
CORS(app)

# Cartella dei disegni PNG (nel DB si salva il percorso) e limite di 2 MB
UPLOAD_DIR = os.path.join(app.static_folder, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_CAPACITY = 50   # numero massimo di persone per stanza


def iso(value):
    return value.isoformat() if value else None


def drawing_to_dict(d):
    return {
        "id": d.id,
        "user_id": d.user_id,
        "username": d.user.username,
        "room_id": d.room_id,
        "file_path": d.file_path,
        "url": "/" + d.file_path,
        "created_at": iso(d.created_at),
    }


def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return error("token mancante", 401)

        token = header[len("Bearer "):].strip()
        if not token:
            return error("token mancante", 401)

        with Session() as s:
            user = user_from_token(s, token)
            if user is None:
                return error("token non valido", 401)
            g.user_id = user.id
        return f(*args, **kwargs)
    return wrapper


def room_for_member(s, room_id):
    room = s.get(Room, room_id)
    if room is None:
        return None, error("stanza non trovata", 404)
    if active_membership(s, g.user_id, room_id) is None:
        return None, error("non sei dentro questa stanza", 403)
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

        token = secrets.token_hex(32)
        user.token = token
        user_id, user_name = user.id, user.username
        s.commit()
        return jsonify(token=token, user={"id": user_id, "username": user_name}), 200


@app.post("/auth/logout")
@require_auth
def logout():
    with Session() as s:
        user = s.get(User, g.user_id)
        if user is not None:
            user.token = None
            s.commit()
    return jsonify(message="logout effettuato"), 200


# ---------- stanze ----------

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
        # prima: capacity < 1
    if isinstance(capacity, bool) or not isinstance(capacity, int) or not 1 <= capacity <= MAX_CAPACITY:
        return error(f'capacity deve essere un intero da 1 a {MAX_CAPACITY}', 400)
    

    with Session() as s:
        room = Room(owner_id=g.user_id, name=name.strip(), capacity=capacity)
        s.add(room)
        s.flush()
        s.add(RoomMember(user_id=g.user_id, room_id=room.id))
        s.commit()
        return jsonify(room_to_dict(room)), 201


@app.get("/rooms")
@require_auth
def list_rooms():
    with Session() as s:
        rooms = s.scalars(select(Room).order_by(Room.id)).all()
        return jsonify([room_to_dict(r) for r in rooms]), 200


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
        # prima: capacity < 1
    if isinstance(capacity, bool) or not isinstance(capacity, int) or not 1 <= capacity <= MAX_CAPACITY:
        return error(f'capacity deve essere un intero da 1 a {MAX_CAPACITY}', 400)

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


@app.post("/rooms/<int:room_id>/join")
@require_auth
def join_room(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if active_membership(s, g.user_id, room_id) is not None:
            return jsonify(message="sei già dentro la stanza"), 200

        jr = s.scalar(
            select(JoinRequest).where(
                JoinRequest.user_id == g.user_id,
                JoinRequest.room_id == room_id,
            )
        )
        if jr is None or jr.status != Status.APPROVED:
            return error("accesso non approvato", 403)
        if count_active(s, room_id) >= room.capacity:
            return error("stanza piena", 409)

        s.add(RoomMember(user_id=g.user_id, room_id=room_id))
        s.commit()
        return jsonify(message="ingresso effettuato"), 201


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

        member.left_at = func.now(6)
        s.commit()
        return jsonify(message="uscita effettuata"), 200


# ---------- richieste di accesso ----------

@app.post("/rooms/<int:room_id>/requests")
@require_auth
def send_request(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if active_membership(s, g.user_id, room_id) is not None:
            return error("sei già membro di questa stanza", 409)

        jr = s.scalar(
            select(JoinRequest).where(
                JoinRequest.user_id == g.user_id,
                JoinRequest.room_id == room_id,
            )
        )
        if jr is None:
            jr = JoinRequest(user_id=g.user_id, room_id=room_id, status=Status.PENDING)
            s.add(jr)
        elif jr.status == Status.REJECTED:
            jr.status = Status.PENDING
            jr.created_at = func.now()
            jr.decided_at = None
        else:
            return error("richiesta già inviata", 409)

        s.commit()
        return jsonify(join_request_to_dict(jr)), 201


@app.get("/rooms/<int:room_id>/requests/me")
@require_auth
def my_request(room_id):
    with Session() as s:
        if s.get(Room, room_id) is None:
            return error("stanza non trovata", 404)
        jr = s.scalar(
            select(JoinRequest).where(
                JoinRequest.user_id == g.user_id,
                JoinRequest.room_id == room_id,
            )
        )
        if jr is None:
            return jsonify(status="NOT_REQUESTED"), 200
        return jsonify(status=jr.status.value), 200


@app.get("/rooms/<int:room_id>/requests")
@require_auth
def list_requests(room_id):
    with Session() as s:
        room = s.get(Room, room_id)
        if room is None:
            return error("stanza non trovata", 404)
        if room.owner_id != g.user_id:
            return error("solo il proprietario può vedere le richieste", 403)

        stmt = select(JoinRequest).where(JoinRequest.room_id == room_id).order_by(JoinRequest.id)
        status = request.args.get("status")
        if status:
            if status.upper() not in Status.__members__:
                return error("status deve essere PENDING, APPROVED o REJECTED", 400)
            stmt = stmt.where(JoinRequest.status == Status[status.upper()])
        else:
            stmt = stmt.where(JoinRequest.status == Status.PENDING)

        reqs = s.scalars(stmt).all()
        return jsonify([join_request_to_dict(r) for r in reqs]), 200


@app.patch("/requests/<int:request_id>")
@require_auth
def decide_request(request_id):
    data = json_body()
    if data is None or data.get("status") not in ("APPROVED", "REJECTED"):
        return error("status deve essere APPROVED o REJECTED", 400)

    with Session() as s:
        jr = s.get(JoinRequest, request_id)
        if jr is None:
            return error("richiesta non trovata", 404)
        if jr.room.owner_id != g.user_id:
            return error("solo il proprietario può decidere", 403)
        if jr.status != Status.PENDING:
            return error("richiesta già decisa", 409)

        if data["status"] == "APPROVED":
            if count_active(s, jr.room_id) >= jr.room.capacity:
                return error("stanza piena", 409)
            s.add(RoomMember(user_id=jr.user_id, room_id=jr.room_id))
            jr.status = Status.APPROVED
        else:
            jr.status = Status.REJECTED

        jr.decided_at = func.now()
        s.commit()
        return jsonify(join_request_to_dict(jr)), 200


# ---------- messaggi ----------

@app.get("/rooms/<int:room_id>/messages")
@require_auth
def get_messages(room_id):
    limit = request.args.get("limit", default=50, type=int)
    limit = max(1, min(limit, 200))
    with Session() as s:
        _, err = room_for_member(s, room_id)
        if err:
            return err
        msgs = s.scalars(
            select(Message)
            .where(Message.room_id == room_id)
            .order_by(Message.id.desc())
            .limit(limit)
        ).all()
        return jsonify([message_to_dict(m) for m in reversed(msgs)]), 200


@app.post("/rooms/<int:room_id>/messages")
@require_auth
def send_message(room_id):
    data = json_body()
    if data is None:
        return error("corpo JSON non valido", 400)
    body = data.get("body")
    if not isinstance(body, str) or not body.strip() or len(body) > 2000:
        return error("body obbligatorio, massimo 2000 caratteri", 400)

    with Session() as s:
        _, err = room_for_member(s, room_id)
        if err:
            return err
        msg = Message(user_id=g.user_id, room_id=room_id, body=body.strip())
        s.add(msg)
        s.commit()
        return jsonify(message_to_dict(msg)), 201


# ---------- disegni ----------

@app.post("/rooms/<int:room_id>/drawings")
@require_auth
def upload_drawing(room_id):
    with Session() as s:
        _, err = room_for_member(s, room_id)
        if err:
            return err

        file = request.files.get("image")
        if file is None:
            return error("manca il file nel campo 'image' (multipart/form-data)", 400)
        data = file.read()
        if not data.startswith(PNG_SIGNATURE):
            return error("il file deve essere un PNG", 400)

        nome = f"{uuid.uuid4().hex}.png"
        percorso = os.path.join(UPLOAD_DIR, nome)
        with open(percorso, "wb") as f:
            f.write(data)

        drawing = Drawing(user_id=g.user_id, room_id=room_id, file_path=f"static/uploads/{nome}")
        s.add(drawing)
        try:
            s.commit()
        except Exception:
            s.rollback()
            os.remove(percorso)
            raise
        return jsonify(drawing_to_dict(drawing)), 201


@app.get("/rooms/<int:room_id>/drawings")
@require_auth
def list_drawings(room_id):
    with Session() as s:
        _, err = room_for_member(s, room_id)
        if err:
            return err
        disegni = s.scalars(
            select(Drawing).where(Drawing.room_id == room_id).order_by(Drawing.id)
        ).all()
        return jsonify([drawing_to_dict(d) for d in disegni]), 200


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)