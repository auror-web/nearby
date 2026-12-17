from flask import jsonify, request


def error(message, status):
    """Restituisce una risposta JSON di errore con il relativo status code."""
    return jsonify(error=message), status


def json_body():
    """Restituisce il corpo JSON come dict, oppure None se non è valido."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def iso(value):
    """Converte un datetime in stringa ISO 8601, oppure None."""
    return value.isoformat() if value else None


def room_to_dict(room):
    """Converte un oggetto Room in dizionario."""
    return {
        "id": room.id,
        "name": room.name,
        "capacity": room.capacity,
        "owner_id": room.owner_id,
        "created_at": iso(room.created_at),
    }


def join_request_to_dict(jr):
    """Converte un oggetto JoinRequest in dizionario."""
    return {
        "id": jr.id,
        "user_id": jr.user_id,
        "username": jr.user.username,
        "room_id": jr.room_id,
        "status": jr.status.value,
        "created_at": iso(jr.created_at),
        "decided_at": iso(jr.decided_at),
    }


def message_to_dict(msg):
    """Converte un oggetto Message in dizionario (da chiamare con la sessione aperta)."""
    return {
        "id": msg.id,
        "user_id": msg.user_id,
        "username": msg.user.username,
        "room_id": msg.room_id,
        "body": msg.body,
        "created_at": iso(msg.created_at),
    }