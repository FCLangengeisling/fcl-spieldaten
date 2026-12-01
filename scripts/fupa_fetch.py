#!/usr/bin/env python3
"""FuPa-Abgleich FC Langengeisling: holt Spiele, Tabelle und Kader der fuenf
Erwachsenen-Teams. Schreibt zwei Dateien:
  roh.json    vollstaendige Daten (Eingabe fuer den Framer-CMS-Abgleich)
  daten.json  kompakt, wird von der Website live geladen

Aufruf: python3 scripts/fupa_fetch.py [zielordner]
Quelle: www.fupa.net, Daten stehen im HTML als window.REDUX_DATA (keine offizielle API).
"""
import json, os, re, subprocess, sys, datetime
from zoneinfo import ZoneInfo

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SAISON = "2026-27"
TEAMS = [  # slug auf der Website, Anzeigename, FuPa-Kennung, Bereich
    ("herren-i", "Herren I", "fc-langengeisling-m1", "Herren"),
    ("herren-ii", "Herren II", "fc-langengeisling-m2", "Herren"),
    ("herren-iii", "Herren III", "fc-langengeisling-m3", "Herren"),
    ("damen-i", "Damen I", "fc-langengeisling-w1", "Damen"),
    ("damen-ii", "Damen II", "fc-langengeisling-w2", "Damen"),
]
BERLIN = ZoneInfo("Europe/Berlin")
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
POS = {"Torwart": "Tor", "Abwehr": "Abwehr", "Mittelfeld": "Mittelfeld", "Angriff": "Angriff"}


def redux(url):
    html = subprocess.run(["curl", "-s", "-L", "-A", UA, url], capture_output=True, text=True, check=True).stdout
    m = re.search(r"window\.REDUX_DATA\s*=\s*(\{.*?\});?\s*</script>", html, re.S)
    if not m:
        raise RuntimeError(f"Keine Daten unter {url}")
    return json.loads(m.group(1))


def walk(o, hit):
    if isinstance(o, dict):
        hit(o)
        for v in o.values():
            walk(v, hit)
    elif isinstance(o, list):
        for v in o:
            walk(v, hit)


def name(team):
    n = team.get("name")
    return (n.get("full") if isinstance(n, dict) else n or "").strip()


def is_fcl(n):
    return "langengeisling" in n.lower()


def spiele(kennung):
    # /matches liefert die kommenden Spiele, ?pointer=prev die bereits gespielten der Saison
    found = {}
    for suffix in ("matches", "matches?pointer=prev"):
        data = redux(f"https://www.fupa.net/team/{kennung}-{SAISON}/{suffix}")
        walk(data, lambda o: found.__setitem__(o["id"], o) if {"homeTeam", "awayTeam", "kickoff", "id"} <= o.keys() else None)
    out, ligen = [], {}
    jetzt = datetime.datetime.now(datetime.timezone.utc)
    for m in found.values():
        comp = m.get("competition") or {}
        slug = comp.get("slug") or ""
        wettbewerb = comp.get("name") or "Spiel"
        if slug == "testspiele":
            wettbewerb = "Testspiel"
        elif slug and "pokal" not in slug:
            ligen[slug] = ligen.get(slug, 0) + 1  # Liga = haeufigster Wettbewerb ohne Test und Pokal
        heim, gast = name(m["homeTeam"]), name(m["awayTeam"])
        hg, ag = m.get("homeGoal"), m.get("awayGoal")
        gespielt = hg is not None and ag is not None
        abgesagt = "cancelled" in (m.get("flags") or [])
        anstoss = datetime.datetime.fromisoformat(m["kickoff"])
        out.append({
            "kommend": not gespielt and not abgesagt and anstoss > jetzt,
            "abgesagt": abgesagt,
            "fupaId": str(m["id"]),
            "datum": m["kickoff"],
            "heim": heim, "gast": gast,
            "heimspiel": is_fcl(heim),
            "gegner": gast if is_fcl(heim) else heim,
            "wettbewerb": wettbewerb,
            "ergebnis": f"{hg}:{ag}" if gespielt else "",
            "gespielt": gespielt,
        })
    out.sort(key=lambda s: s["datum"])
    liga_slug = max(ligen, key=ligen.get) if ligen else None
    return out, liga_slug


def tabelle(liga_slug):
    data = redux(f"https://www.fupa.net/league/{liga_slug}/standing")
    rows = {}
    walk(data, lambda o: rows.__setitem__(name(o["team"]), o) if {"rank", "points", "team"} <= o.keys() and isinstance(o["team"], dict) else None)
    out = []
    for r in sorted(rows.values(), key=lambda r: r["rank"]):
        out.append({
            "platz": r["rank"], "verein": name(r["team"]), "sp": r["matches"], "s": r["wins"], "u": r["draws"],
            "n": r["defeats"], "tore": f'{r["ownGoals"]}:{r["againstGoals"]}', "diff": r["goalDifference"], "pkt": r["points"],
            # FuPa-Zone: up1 Aufstieg, up2 Aufstiegsrelegation, down1 Abstiegsrelegation, down2 Abstieg
            "zone": r.get("mark") or "",
        })
    return out


def kader(kennung):
    data = redux(f"https://www.fupa.net/team/{kennung}-{SAISON}")
    found = {}
    walk(data, lambda o: found.__setitem__(o["id"], o) if {"firstName", "lastName", "id"} <= o.keys() and "position" in o else None)
    out = []
    for p in found.values():
        if p.get("isDeactivated") or not p.get("matches"):
            continue  # nur wer in dieser Saison mindestens einmal gespielt hat
        pos = p.get("position")
        pos = pos.get("name") if isinstance(pos, dict) else pos
        out.append({"nr": p.get("jerseyNumber") or "", "name": f'{p["firstName"]} {p["lastName"]}'.strip(),
                    "position": POS.get(pos, pos or "Ohne Position"), "einsaetze": p.get("matches") or 0})
    return out


def heute_text():
    d = datetime.datetime.now(BERLIN)
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}"


def kompakt(result):
    """Format fuer die Website: Teams nach Slug, Spiele flach mit Team-Slug."""
    teams, spiele = {}, []
    for t in result["teams"]:
        e = t["eigen"] or {}
        teams[t["slug"]] = {
            "name": t["name"], "bereich": t["bereich"], "liga": t["liga"],
            "platz": e.get("platz"), "teamzahl": len(t["tabelle"]), "spiele": e.get("sp"),
            "tore": e.get("tore"), "diff": e.get("diff"), "punkte": e.get("pkt"),
            "tabelle": t["tabelle"], "kader": [{k: p[k] for k in ("nr", "name", "position")} for p in t["kader"]],
        }
        for s in t["spiele"]:
            spiele.append({"team": t["slug"], **{k: s[k] for k in ("datum", "heim", "gast", "heimspiel", "wettbewerb", "ergebnis", "gespielt", "abgesagt")}})
    spiele.sort(key=lambda s: s["datum"])
    return {"stand": result["stand"], "abgerufen": result["abgerufen"], "teams": teams, "spiele": spiele}


def main():
    ziel = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(ziel, exist_ok=True)
    result = {"stand": heute_text(), "abgerufen": datetime.datetime.now(BERLIN).isoformat(timespec="minutes"), "teams": []}
    for slug, anzeige, kennung, bereich in TEAMS:
        sp, liga_slug = spiele(kennung)
        tab = tabelle(liga_slug) if liga_slug else []
        liga_name = next((s["wettbewerb"] for s in sp if s["wettbewerb"] not in ("Testspiel",) and "pokal" not in s["wettbewerb"].lower()), "")
        eigen = next((r for r in tab if is_fcl(r["verein"])), None)
        if not sp or not tab:
            raise RuntimeError(f"{anzeige}: keine Daten von FuPa, nichts wird ueberschrieben")
        result["teams"].append({
            "slug": slug, "name": anzeige, "bereich": bereich, "kennung": kennung, "ligaSlug": liga_slug, "liga": liga_name,
            "tabelle": tab, "eigen": eigen, "spiele": sp, "kader": kader(kennung),
        })
        print(f"{anzeige}: {len(sp)} Spiele, Tabelle {len(tab)} Teams, Platz {eigen and eigen['platz']}, Kader {len(result['teams'][-1]['kader'])}", file=sys.stderr)
    with open(os.path.join(ziel, "roh.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    with open(os.path.join(ziel, "daten.json"), "w", encoding="utf-8") as f:
        json.dump(kompakt(result), f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
