import json, os, sys, tempfile, itertools
tmp = tempfile.mkdtemp()
os.environ.update(ARTH_UPLOAD_DIR=tmp, DATABASE_URL=f"sqlite:///{tmp}/p.db", ARTH_DEMO_MODE="true")
os.environ.pop("ANTHROPIC_API_KEY", None)
sys.path.insert(0, "/home/claude/arth/backend")
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
for b in [("stock","DEMOCONS",120,2100),("stock","DEMODEF",60,2900),("stock","DEMOAUTO",800,30),("stock","DEMOPHARMA",150,600),("fund","DEMO-MF-002",3000,45),("fund","DEMO-MF-001",2000,40)]:
    c.post("/api/portfolio/holdings", json=dict(zip(["kind","identifier","qty","avg_cost"], b)))
for s in ["DEMOSMALL","DEMOPOWER","DEMOIT"]:
    c.post(f"/api/watchlist/{s}")
c.post("/api/library/report/DEMODIAG")
c.post("/api/library", json={"kind":"thesis","symbol":"DEMOSMALL","title":"Automation components: a decade-long runway?","body":"Thesis: factory automation in India is early, and the company has a niche in precision motion components.\nWhat must go right: capacity expansion fills at current margins; ROCE stays above 30%.\nInvalidation: two years of ROCE below 25%, or rising receivable days.\nEntry: valuation is rich (P/E ~56). Wait for earnings to catch up or a market drawdown."})
F = {}
def get(p): F[p] = c.get("/api"+p).json()
for p in ["/health","/market/overview","/portfolio/analysis","/watchlist","/companies","/screen/fields","/radar","/sources","/library","/library?kind=thesis","/library?kind=report","/library?kind=note"]:
    get(p)
F["/health"]["preview"] = True
syms = [x["symbol"] for x in F["/companies"]]
for s in syms: get(f"/companies/{s}/report")
cats = ["", "Index", "Large Cap", "Flexi Cap", "Small Cap", "Mid Cap", "ELSS", "Thematic", "Debt", "Liquid", "Hybrid"]
for cat in cats: get(f"/funds?category={cat.replace(' ','%20')}")
codes = [f["scheme_code"] for f in F["/funds?category="]]
for code in codes: get(f"/funds/{code}")
for a, b in itertools.permutations(codes, 2): get(f"/funds/overlap/{a}/{b}")
F["__universe"] = c.post("/api/screen", json={"filters": [], "sort": "roce_avg_5"}).json()["results"]
from app.analytics.screener import PRESETS
F["__presets"] = {k: [list(f) for f in v["filters"]] for k, v in PRESETS.items()}
chats = ["Analyse DEMOCONS using Buffett and Lynch's frameworks","Find small-cap companies with improving ROCE and strong cash flows","Compare DEMOPHARMA and DEMODIAG","Which companies could benefit from defence indigenisation?","Find undervalued companies with strong balance sheets","Compare Demo Flexi Cap Fund with other flexi-cap funds","Analyse my portfolio and identify concentration risks","Challenge my thesis: DEMOSMALL will compound at 30% for a decade","What would Buffett disagree with in a bull case for DEMOEMS?"] + [f"Analyse {s} and challenge the bull case" for s in syms]
F["__chat"] = {q: c.post("/api/chat", json={"messages":[{"role":"user","content":q}]}).json() for q in chats}
out = "/home/claude/arth/frontend/lib/preview-data.json"
json.dump(F, open(out, "w"), default=str, separators=(",", ":"))
print(len(F), os.path.getsize(out)//1024, "KB")
