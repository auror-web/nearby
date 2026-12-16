"""utils.py: funzioni di conversione in JSON, senza dipendenze da Flask."""


def message_to_dict(msg):
    """Converte un Message in dizionario. Va chiamata con la sessione ancora aperta."""
    return {
        "id": msg.id,
        "user_id": msg.user_id,
        "username": msg.user.username,
        "room_id": msg.room_id,
        "body": msg.body,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }
