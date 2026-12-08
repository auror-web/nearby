import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

engine = create_engine(os.environ["DATABASE_URL"])
Session = sessionmaker(engine)

def now():
    return datetime.now(timezone.utc)

class Base(DeclarativeBase):
    pass