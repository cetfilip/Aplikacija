from flask import Flask, render_template

# Pokreće početnu Flask aplikaciju.
app = Flask(__name__)

# Prikazuje početnu stranicu.
@app.get("/")
def index():
    return render_template("landing.html")
