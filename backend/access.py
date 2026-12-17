"""access.py: regole di accesso condivise tra Flask (app.py) e FastAPI (ws_app.py).

Non importa né Flask né FastAPI: lavora solo con una sessione SQLAlchemy,
così la stessa versione si può usare in entrambi i servizi.
"""
from sqlalchemy import func, select

from models import Room, RoomMember, User


def user_from_token(s, token):
    """Ritorna l'utente che ha questo token, oppure None.

    Il token è la colonna users.token, scritta al login e azzerata al logout.
    """
    if not token:
        return None
    return s.scalar(select(User).where(User.token == token))


def active_membership(s, user_id, room_id):
    """Ritorna la membership attiva di un utente in una room, oppure None.

    Attiva = riga di room_members con left_at vuoto. Il proprietario della room
    conta sempre come membro: per lui ritorna la Room.
    """
    member = s.scalar(
        select(RoomMember).where(
            RoomMember.user_id == user_id,
            RoomMember.room_id == room_id,
            RoomMember.left_at.is_(None),
        )
    )
    if member is not None:
        return member
    return s.scalar(select(Room).where(Room.id == room_id, Room.owner_id == user_id))


def count_active(s, room_id):
    """Ritorna il numero di membri attualmente attivi nella stanza."""
    return s.scalar(
        select(func.count())
        .select_from(RoomMember)
        .where(
            RoomMember.room_id == room_id,
            RoomMember.left_at.is_(None),
        )
    )