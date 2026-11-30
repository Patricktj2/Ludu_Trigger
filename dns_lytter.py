import os
import re
import time
import psycopg
import requests

API_URL = "http://127.0.0.1:8000"
LOGFIL = "/var/log/dnsmasq.log"

# Regex til dnsmasq-linjer som: "... query[A] www.bet365.dk from 192.168.20.10"
#   \[A\]            atoms: [ og ] er escaped, så de matcher som almindelige tegn
#   [a-z0-9.-]+      set + kvantor: et eller flere tegn, som et domænenavn må have
#   ( ... )          gruppe: det er domænet, vi henter ud med group(1)
MONSTER = re.compile(r"query\[A\] ([a-z0-9.-]+) from", re.IGNORECASE)


def find_domaene(linje):
    """Returnerer domænenavnet fra en dnsmasq-linje (små bogstaver), eller None."""
    match = MONSTER.search(linje)
    if match:
        return match.group(1).lower()
    return None


def find_gambling(navn, domaener):
    """Returnerer det gambling-domæne, navnet hører til (også underdomæner), eller None."""
    for d in domaener:
        if navn == d or navn.endswith("." + d):
            return d
    return None


def main():
    conn = psycopg.connect(
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host="localhost",
        autocommit=True,
    )
    domaener = dict(conn.execute("SELECT domaene, id FROM domaener").fetchall())
    headers = {"Authorization": "Bearer " + os.environ["API_TOKEN"]}
    sidst_sendt = {}            # domæne -> tidspunkt for sidste hændelse

    with open(LOGFIL) as log:
        log.seek(0, 2)          # hop til slutningen af filen: kun nye linjer
        while True:
            linje = log.readline()
            if not linje:       # ingen ny linje endnu
                time.sleep(0.2)
                continue

            navn = find_domaene(linje)
            if navn is None:
                continue
            domaene = find_gambling(navn, domaener)
            if domaene is None:
                continue

            nu = time.time()
            if nu - sidst_sendt.get(domaene, 0) < 30:   # samme domæne max hver 30. sek.
                continue
            sidst_sendt[domaene] = nu

            session = conn.execute(
                "SELECT id FROM sessions WHERE afsluttet IS NULL "
                "ORDER BY startet DESC LIMIT 1"
            ).fetchone()
            if session is None:
                print("Ingen aktiv session")
                continue

            try:
                r = requests.post(
                    API_URL + "/haendelser",
                    headers=headers,
                    json={"session_id": session[0], "type": "dns_opslag",
                          "domaene_id": domaener[domaene]},
                    timeout=5,
                )
                print(domaene, "->", r.status_code)
            except requests.RequestException as e:
                print("Fejl ved at sende:", e)


if __name__ == "__main__":      # kun når filen køres direkte, ikke når pytest importerer den
    main()