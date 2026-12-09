#!/usr/bin/env python3
"""Weekly refresh for the SWINGS course finder.

Usage:
  python3 refresh_courses.py current.html new_rows.json removed_names.json out.html DATE_LABEL

new_rows.json: rows for courses that are on Trackman's page but not in the finder, each
  [name, difficulty, location, tag_indexes_dot_joined, par, yards, created_yyyy_mm_dd, image_file]
  (image_file = the part of image.url after https://cdn.trackmangolf.com/course-resources/)
  using the same tag index order as TAGS below (as produced by the extraction snippet).
removed_names.json: names in the finder that are no longer on Trackman's page.
Prints a summary of what changed.
"""
import json, re, sys
TAGS = ["VirtualGolf3","VirtualGolf3Plus","Par3Course","JuniorTee","ForwardTees","TopGlobal","MostPopular",
        "TourVenue","Major","BroadcastEvent","Links","Parkland","Featured","Licensed","test","DRNewest"]

US_STATES = {"Alabama","Alaska","Arizona","Arkansas","California","Colorado","Connecticut","Delaware","Florida","Georgia",
 "Hawaii","Idaho","Illinois","Indiana","Iowa","Kansas","Kentucky","Louisiana","Maine","Maryland","Massachusetts","Michigan",
 "Minnesota","Mississippi","Missouri","Montana","Nebraska","Nevada","New Hampshire","New Jersey","New Mexico","New York",
 "North Carolina","North Dakota","Ohio","Oklahoma","Oregon","Pennsylvania","Rhode Island","South Carolina","South Dakota",
 "Tennessee","Texas","Utah","Vermont","Virginia","Washington","West Virginia","Wisconsin","Wyoming"}
US_ABBR = {"IL":"Illinois","PA":"Pennsylvania","FL":"Florida","MT":"Montana","WI":"Wisconsin","WA":"Washington"}
US_CITY = {"West Hartford":"Connecticut","Frisco":"Texas"}
CA_CITY = {"British Columbia":"British Columbia","Whistler":"British Columbia","Vancouver":"British Columbia",
           "Toronto":"Ontario","Ontario":"Ontario","Ancaster":"Ontario","Cambridge":"Ontario","Thornton":"Ontario",
           "Ottawa":"Quebec",
           "Quebec":"Quebec","Ile Bizard":"Quebec","Cape Breton":"Nova Scotia","Rothesay":"New Brunswick",
           "Riverside Estates":"Saskatchewan"}
SCOT = {"Inverness","Blairgowrie","Linlithgow","Dornoch","Ayrshire","St Andrews","Turnberry"}
WALES = {"Llanelli","Aberystwyth","Montgomery"}
NI = {"Londonderry","Newcastle","Portrush"}
FICTIONAL_NAMES = {"London Gardens","Tokyo Gardens"}
COUNTRY_FIX = {"UAE":"United Arab Emirates","Dubai UAE":"United Arab Emirates","The Bahamas":"Bahamas","Bahamas":"Bahamas",
  "B.W.I.":"Anguilla","Santiago de Querétaro":"Mexico","Singapore":"Singapore","Melbourne Australia":"Australia",
  "Horsens Denmark":"Denmark","Fagervik Sweden":"Sweden","France":"France","Germany":"Germany"}

def norm_loc(name, loc):
    loc = loc.strip()
    parts = [p.strip() for p in re.split(r"[,.]", loc) if p.strip()]
    last = parts[-1]
    first = parts[0]
    if "B.W.I." in loc:
        return "Anguilla", None, "Anguilla"
    if loc == "Fictional Course" or name in FICTIONAL_NAMES:
        return "Fantasy", None, "Fantasy course"
    if last in ("US","USA","United States") or last in US_ABBR or (len(parts)==2 and parts[1] in ("WA",)):
        st = None
        for p in parts:
            if p in US_STATES: st = p
            elif p in US_ABBR: st = US_ABBR[p]
            elif p in US_CITY: st = US_CITY[p]
        if loc.startswith("Minnesota US"): st = "Minnesota"
        return "USA", st, f"{st}, USA" if st else "USA"
    if loc.startswith("Minnesota US"):
        return "USA", "Minnesota", "Minnesota, USA"
    if last == "Canada":
        prov = next((CA_CITY[x] for x in parts if x in CA_CITY), None)
        city = first if first not in CA_CITY or first in ("British Columbia","Ontario","Quebec") else first
        disp = f"{first}, {prov}" if prov and first != prov else (f"{prov}, Canada" if prov else "Canada")
        return "Canada", prov, disp
    if last in ("UK","United Kingdom","England","Scotland","Wales","Northern Ireland"):
        town = first
        if last == "Scotland" or town in SCOT: c = "Scotland"
        elif last == "Wales" or town in WALES: c = "Wales"
        elif last == "Northern Ireland" or town in NI: c = "Northern Ireland"
        else: c = "England"
        if "Bondhay" in loc: town = "Worksop"
        return c, None, f"{town}, {c}" if town not in ("UK","United Kingdom") else c
    for k, v in COUNTRY_FIX.items():
        if loc == k or last == k:
            return v, None, (f"{first}, {v}" if first != k and first != v else v)
    c = last
    return c, None, (f"{first}, {c}" if first != c else c)


def norm_row(i, r):
    name, diff, loc, tagstr, par, dist, created = r[:7]
    image = r[7] if len(r) > 7 else None
    tags = [TAGS[int(t)] for t in str(tagstr).split(".") if t != ""]
    country, sub, disp = norm_loc(name, loc)
    name = re.sub(r"\s+", " ", name).strip()
    p3 = "Par3Course" in tags or (par and par in (27, 54) and dist and dist < 3000)
    fmt = "par3" if p3 else ("18" if par and par >= 60 else "short")
    t = [x for x in tags if x not in ("Featured","Licensed","test","DRNewest","Parkland")]
    if "BroadcastEvent" in tags or "TourVenue" in tags: t.append("RecentTour")
    o = {"id": i, "n": name, "d": diff, "c": country, "st": sub, "l": disp, "p": par, "y": dist, "f": fmt, "a": created, "t": t}
    if image: o["i"] = image
    return o

def main():
    cur, new_f, rem_f, out_f, date_label = sys.argv[1:6]
    html = open(cur, encoding="utf-8").read()
    m = re.search(r"const COURSES = (\[.*?\]);\n", html, re.S)
    courses = json.loads(m.group(1))
    new_rows = json.load(open(new_f, encoding="utf-8"))
    removed = set(json.load(open(rem_f, encoding="utf-8")))
    before = len(courses)
    courses = [c for c in courses if c["n"] not in removed]
    have = {c["n"] for c in courses}
    nid = max(c["id"] for c in courses) + 1
    added = []
    for r in new_rows:
        o = norm_row(nid, r); nid += 1
        if o["n"] in have: continue
        courses.append(o); added.append(o)
    data = json.dumps(courses, ensure_ascii=False, separators=(",", ":"))
    html = html[:m.start(1)] + data + html[m.end(1):]
    html = re.sub(r"<footer>\d+ courses from Trackman's library, checked [^.]+\.", f"<footer>{len(courses)} courses from Trackman's library, checked {date_label}.", html)
    open(out_f, "w", encoding="utf-8").write(html)
    print(f"before {before}, after {len(courses)}")
    print("added:", [f"{o['n']} ({o['l']})" for o in added])
    print("removed:", sorted(removed))

if __name__ == "__main__":
    main()
