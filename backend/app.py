
from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy import text
from db import Session

#Creo l'app 
app = Flask(__name__)
CORS(app)

#Attivo il CORS
@app.get("/stato")
def stato():
    with Session() as s:
        s.execute(text("SELECT 1"))
    return jsonify(status="ok")

#Avvio il server
if __name__ == "__main__":
    app.run(port=5000, debug=True)