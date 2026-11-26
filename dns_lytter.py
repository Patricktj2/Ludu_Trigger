import os
import re
import time

import psycopg
import requests

conn = psycopg.connect(
    dbname=os.environ["DB_NAME"],
    user=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    host="localhost",
    autocommit=True,
)
domaener = dict(conn.execute("SELECT domaene, id FROM domaener").fetchall())  # Fx {"bet365.dk": 1}
headers = {"Authorization": "Bearer " + os.environ["API_TOKEN"]}
sidst_sendt = {}  # Hvornår hvert domæne sidst gav en hændelse

log = open("/var/log/dnsmasq.log")
log.seek(0, 2)  # 0 = Starten af filens (linjens) bytes, 2 = Fra slutningen af filen
print("Lytter -", len(domaener), "domæner")

while True:
    linje = log.readline()
    if not linje: #Tjekker om der er en ny linje hvert 200 milisekundt
        time.sleep(0.2)  # Ingen nye linjer endnu
        continue

    m = re.search(r"query\[A\] (\S+) from", linje)
    # query\[  = teksten "query[" (\[ betyder et almindeligt [-tegn)
    # A\]      = "A]" - kun IPv4-opslag
    # (\S+)    = fanger domænet: alle tegn indtil næste mellemrum
    # from     = teksten efter domænet, så vi ved det er en opslagslinje

    if not m: # Hvis linjen ikke er et dns opslag går den videre
        continue

    navn = m.group(1).lower() # Henter domænet via regex og konvertere det til små bogstaver

    domaene = None

    for d in domaener: # Går igennem hvert domæne i databasen
        if navn == d or navn.endswith("." + d):  # Tjekker både navnet og underdomæner med navn.endswith("." + d) så den kun tjekker xxx.bet365.dk f.eks
            domaene = d
    if domaene is None:
        continue

    if time.time() - sidst_sendt.get(domaene, 0) < 30:  # Spring over hvis domænet gav en hændelse for under 30 sek. siden
        continue                                        # En browser laver mange DNS-opslag når en side åbnes, så vi sender kun én hændelse
    sidst_sendt[domaene] = time.time()

    session = conn.execute(
        "SELECT id FROM sessions WHERE afsluttet IS NULL ORDER BY startet DESC LIMIT 1" #Finder kun den aktive og nyeste session, hvor LIMIT 1 kun giver en række
    ).fetchone() #Henter rækken som en tuple
    if session is None:
        print("Ingen aktiv session:", domaene)
        continue

    try:
        r = requests.post(
            "http://localhost:8000/haendelser",
            json={"session_id": session[0], "type": "dns_opslag", "domaene_id": domaener[domaene]},
            headers=headers,
            timeout=3,
        )
        print("DNS-opslag:", domaene, "- svar", r.status_code)
    except requests.RequestException as e:
        print("Fejl ved afsendelse:", e)