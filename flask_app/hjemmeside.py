import io
import os
import psycopg
from datetime import timedelta
from flask import Flask, render_template, Response
from matplotlib.figure import Figure

app = Flask(__name__)

# Forbindelse til databasen. Oplysningerne kommer fra config.env, ikke fra koden
def hent_forbindelse():
    return psycopg.connect(
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host="localhost",
    )

# Henter alt data for én session. Bruges af både siden og grafen
def hent_data(session_id):
    with hent_forbindelse() as forbindelse:
        session = forbindelse.execute(
            "SELECT startet, afsluttet FROM sessions WHERE id = %s", (session_id,)
        ).fetchone()
        if session is None:
            return None
        start = session[0]
        # Kun data fra sessionens start og frem
        maalinger = forbindelse.execute(
            "SELECT sensor, vaerdi, tidspunkt FROM maalinger "
            "WHERE session_id = %s AND tidspunkt >= %s ORDER BY tidspunkt",
            (session_id, start),
        ).fetchall()
        haendelser = forbindelse.execute(
            "SELECT h.type, h.tidspunkt, d.domaene, d.kategori FROM haendelser h "
            "LEFT JOIN domaener d ON d.id = h.domaene_id "
            "WHERE h.session_id = %s AND h.tidspunkt >= %s "
            "AND h.type IN ('dns_opslag', 'vibration') "
            "ORDER BY h.tidspunkt",
            (session_id, start),
        ).fetchall()
    return start, session[1], maalinger, haendelser

# Gennemsnit af en liste. Giver None, hvis listen er tom
def gennemsnit(vaerdier):
    if len(vaerdier) == 0:
        return None
    return sum(vaerdier) / len(vaerdier)

# For hvert dns_opslag: puls og GSR i hvile mod de næste 30 sek.
def lav_opsummering(start, afsluttet, maalinger, haendelser):
    # Hvileniveau = gennemsnit af sessionens første 60 sek.
    graense = start + timedelta(seconds=60)
    hvile = {}
    for sensor in ("puls", "gsr"):
        hvile[sensor] = gennemsnit(
            [m[1] for m in maalinger if m[0] == sensor and m[2] < graense]
        )
    sidste_maaling = max([m[2] for m in maalinger], default=start)

    raekker = []
    for haendelse_type, tidspunkt, domaene, kategori in haendelser:
        if haendelse_type != "dns_opslag":
            continue
        slut = tidspunkt + timedelta(seconds=30)
        raekke = {
            "domaene": domaene,
            "kategori": kategori,
            "sekunder": int((tidspunkt - start).total_seconds()),
            # Sessionen kører, og de 30 sek. er ikke gået endnu
            "maaler_stadig": afsluttet is None and sidste_maaling < slut,
        }
        for sensor in ("puls", "gsr"):
            efter = gennemsnit(
                [m[1] for m in maalinger
                 if m[0] == sensor and tidspunkt <= m[2] <= slut]
            )
            raekke[sensor + "_hvile"] = hvile[sensor]
            raekke[sensor + "_efter"] = efter
            if hvile[sensor] and efter is not None:
                raekke[sensor + "_pct"] = (efter - hvile[sensor]) / hvile[sensor] * 100
            else:
                raekke[sensor + "_pct"] = None
        raekker.append(raekke)
    return raekker

# Forsiden: liste over alle sessioner, nyeste først
@app.route("/")
def forside():
    with hent_forbindelse() as forbindelse:
        sessions = forbindelse.execute(
            "SELECT s.id, k.kode, s.startet, s.afsluttet "
            "FROM sessions s JOIN klienter k ON k.id = s.klient_id "
            "ORDER BY s.startet DESC"
        ).fetchall()
    return render_template("sessions.html", sessions=sessions)


@app.route("/video")
def video():
    return render_template("video.html")

# Side for én session: graf og opsummering
@app.route("/session/<int:session_id>")
def session_side(session_id):
    data = hent_data(session_id)
    if data is None:
        return "Sessionen findes ikke", 404
    start, afsluttet, maalinger, haendelser = data
    opsummering = lav_opsummering(start, afsluttet, maalinger, haendelser)
    # kaerer er True, hvis sessionen ikke er afsluttet. Så genindlæser siden sig selv
    return render_template("session.html", session_id=session_id,
                           opsummering=opsummering, kaerer=afsluttet is None)

# Selve grafen som PNG-billede
@app.route("/graf/<int:session_id>.png")
def graf(session_id):
    data = hent_data(session_id)
    if data is None:
        return "Sessionen findes ikke", 404
    start, afsluttet, maalinger, haendelser = data

    # Sekunder siden sessionens start
    def sekunder(tidspunkt):
        return (tidspunkt - start).total_seconds()

    # Del målingerne op i puls og GSR
    puls_tid = [sekunder(m[2]) for m in maalinger if m[0] == "puls"]
    puls_vaerdi = [m[1] for m in maalinger if m[0] == "puls"]
    gsr_tid = [sekunder(m[2]) for m in maalinger if m[0] == "gsr"]
    gsr_vaerdi = [m[1] for m in maalinger if m[0] == "gsr"]

    # To grafer under hinanden med fælles tidsakse
    figur = Figure(figsize=(12, 7))
    ax_puls, ax_gsr = figur.subplots(2, 1, sharex=True)
    ax_puls.plot(puls_tid, puls_vaerdi, color="red")
    ax_puls.set_ylabel("Puls (bpm)")
    ax_gsr.plot(gsr_tid, gsr_vaerdi, color="blue")
    ax_gsr.set_ylabel("GSR (µS)")
    ax_gsr.set_xlabel("Sekunder siden start")

    # Lodrette streger: sort stiplet = gambling-domæne, orange = vibration
    for haendelse_type, tidspunkt, domaene, kategori in haendelser:
        x = sekunder(tidspunkt)
        if haendelse_type == "dns_opslag":
            ax_puls.axvline(x, color="black", linestyle="--")
            ax_gsr.axvline(x, color="black", linestyle="--")
            ax_puls.text(x + 1, ax_puls.get_ylim()[1], domaene,
                         rotation=90, va="top", fontsize=10)
        else:
            ax_puls.axvline(x, color="orange", linestyle=":")
            ax_gsr.axvline(x, color="orange", linestyle=":")

    # Gem som PNG i hukommelsen og send det til browseren
    billede = io.BytesIO()
    figur.savefig(billede, format="png", dpi=100)
    svar = Response(billede.getvalue(), mimetype="image/png")
    # Browseren må ikke gemme grafen, så den er frisk ved hver opdatering
    svar.headers["Cache-Control"] = "no-store"
    return svar

# Kun til test. På serveren kører gunicorn den
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
