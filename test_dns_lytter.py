from dns_lytter import find_domaene, find_gambling

DOMAENER = {"bet365.dk": 1, "unibet.dk": 2, "danskespil.dk": 3}


def test_finder_domaene_i_linje():
    linje = "Nov 29 17:10:01 dnsmasq[812]: query[A] www.bet365.dk from 192.168.20.10"
    assert find_domaene(linje) == "www.bet365.dk"


def test_store_bogstaver_bliver_smaa():
    linje = "Nov 29 17:10:01 dnsmasq[812]: query[A] WWW.Bet365.DK from 192.168.20.10"
    assert find_domaene(linje) == "www.bet365.dk"


def test_ignorerer_aaaa_opslag():
    linje = "Nov 29 17:10:01 dnsmasq[812]: query[AAAA] www.bet365.dk from 192.168.20.10"
    assert find_domaene(linje) is None


def test_ignorerer_svar_linjer():
    linje = "Nov 29 17:10:01 dnsmasq[812]: reply www.bet365.dk is 5.226.179.1"
    assert find_domaene(linje) is None


def test_praecist_domaene():
    assert find_gambling("bet365.dk", DOMAENER) == "bet365.dk"


def test_underdomaene():
    assert find_gambling("www.unibet.dk", DOMAENER) == "unibet.dk"


def test_ikke_gambling():
    assert find_gambling("dr.dk", DOMAENER) is None


def test_falsk_endelse_matcher_ikke():
    assert find_gambling("notbet365.dk", DOMAENER) is None