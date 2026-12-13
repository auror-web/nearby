from sqlalchemy import inspect
from db import engine, Base
import models

insp = inspect(engine)
for t in Base.metadata.sorted_tables:
    db = {c["name"]: c["nullable"] for c in insp.get_columns(t.name)}
    py = {c.name: c.nullable for c in t.columns}
    errori = []
    for nome in sorted(set(db) | set(py)):
        if nome not in py:
            errori.append(f"{nome}: manca nel modello")
        elif nome not in db:
            errori.append(f"{nome}: non esiste nel database")
        elif db[nome] != py[nome]:
            errori.append(f"{nome}: NULL diverso (controlla | None)")
    print(t.name, "OK" if not errori else errori)