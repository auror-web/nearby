from flask import jsonify, request 
#Se hai un errore ritornami {error: xxx}

def error(message, status):
    return jsonify(error=message), status

#Se il JSON è rotto, vuoto oppure l'header non è JSON, restituisci None 

def json_body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None
#Viene poi chiamata nella route /auth/register

#ritorno data come testo
def iso(value):
    return value.isoformat() if value else None

#Prendo i dati da room e li trasormo in dizionario convertendo crated_at in una stringa
def room_to_dict(room):
    return {
        "id": room.id,
        "name": room.name,
        "capacity": room.capacity,
        "owner_id": room.owner_id,
        "created_at": room.created_at.isoformat() if room.created_at else None,
    }

#Prendo i dati da JoinRequest e li trasormo in dizionario convertendo crated_at e status in una stringa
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

def message_to_dict(m):
    """Message -> dizionario, con il nome dell'autore."""
    return {
        "id": m.id,
        "user_id": m.user_id,
        "username": m.user.username,
        "room_id": m.room_id,
        "body": m.body,
        "created_at": iso(m.created_at),
    }

