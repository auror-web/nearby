# 1. Import: Flask e jsonify da flask, CORS da flask_cors,
#    text da sqlalchemy, Session da db
from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy import text
from db import Session

# 2. Crea l'app e attiva il CORS
app = Flask(__name__)
CORS(app)

# 3. Route /stato: apre una sessione, esegue SELECT 1, risponde con un JSON
@app.get("/stato")
def stato():
    with Session() as s:
        s.execute(text("SELECT 1"))
    return jsonify(status="ok")

# 4. Avvio del server
if __name__ == "__main__":
    app.run(port=5000, debug=True)