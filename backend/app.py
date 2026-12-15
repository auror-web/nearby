from functools import wraps
import secrets
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from db import Session
from models import User, Room

#Creo l'app 
app = Flask(__name__)
CORS(app)

#Attivo il CORS
@app.get("/stato")
def stato():
    with Session() as s:
        s.execute(text("SELECT 1"))
    return jsonify(status="ok")

def error(message, status):
    return jsonify(error=message), status


def json_body():
    """Ritorna il corpo JSON come dict, oppure None se non è valido."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def room_to_dict(room):
    return {
        "id": room.id,
        "name": room.name,
        "capacity": room.capacity,
        "owner_id": room.owner_id,
        "created_at": room.created_at.isoformat() if room.created_at else None,
    }


def join_request_to_dict(jr):
    return {
        "id": jr.id,
        "user_id": jr.user_id,
        "username": jr.user.username,
        "room_id": jr.room_id,
        "status": jr.status.value,  # Status è un Enum: nel JSON serve la stringa
        "created_at": jr.created_at.isoformat() if jr.created_at else None,
        "decided_at": jr.decided_at.isoformat() if jr.decided_at else None,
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
            user = s.scalar(select(User).where(User.token == token))
            if user is None:
                return error("token non valido", 401)
            g.user_id = user.id
        return f(*args, **kwargs)

    return wrapper

#Registrazione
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
        user_id, user_name = user.id, user.username
        return jsonify(id=user.id, username=user.username), 201

    
#Login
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

    
#Room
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

#Avvio il server
if __name__ == "__main__":
    app.run(port=5000, debug=True)