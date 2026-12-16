from sqlalchemy import func, select
from models import User, RoomMember

def user_from_token(s, token):
    """Trova l'utente che ha quel token. Restituisce l'utente oppure None.

    Il token è la colonna users.token, scritta al login e azzerata al logout.
    """
    return s.scalar(select(User).where(User.token == token))


def active_membership(s, user_id, room_id):
    #Seleziona l'uente che è dentro la stanza con quel quel user_id e romm_id che non è ancora uscito
    return s.scalar(select(RoomMember).where(
        RoomMember.user_id == user_id,
        RoomMember.room_id == room_id,
        RoomMember.left_at.is_(None)))

def count_active(s, room_id):
    #Quante persone sono dentro la stanza adesso?
    return s.scalar(select(func.count()).select_from(RoomMember).where(
        RoomMember.room_id == room_id,
        RoomMember.left_at.is_(None)))