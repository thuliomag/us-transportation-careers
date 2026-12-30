import os, sys, pathlib, tempfile, shutil, json, datetime as dt
R=pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0,str(R)); os.environ["DATABASE_URL"]="sqlite:///"+tempfile.mkdtemp()+"/t.db"
from pipeline import classify as C, adapters as A, adapters_extra as X, run as RUN, records; from backend import db; from fastapi.testclient import TestClient; from backend.main import app
def test_pay(): assert C.annual(3336.75,"biweekly")==86756; assert A.pay("Full Time | $76,608.00 - $120,814.00 Annually")==dict(pay_min=76608.0,pay_max=120814.0,pay_unit="annual"); assert A.pay("a $100,000 grant")=={}
def test_relevance():
    for t in ["Senior Travel Demand Modeler","Transit Planner","Transportation Engineer II","Traffic Engineer","Freight Economist","Regional Planner III - Transportation","Director of Mobility Planning"]: assert C.is_relevant(t),t
    for t in ["Bus Driver - Paratransit","Transportation Planning Internship","Global Mobility Manager","Traffic Signal Technician","Transportation Security Officer","Software Engineer, Traffic","Senior Bridge Engineer - Transportation","Transporter","Vehicle Technician","Transition Manager","Research Scientist"]: assert not C.is_relevant(t),t
    assert C.is_relevant("Research Scientist","travel behavior models and traffic simulation for urban mobility") and not C.is_relevant("Research Scientist","protein folding")
    assert records.in_us("Boston, MA") and records.in_us("Santa Fe, New Mexico") and not records.in_us("Toronto, Ontario, Canada")
def test_neogov():
    h='<ul><li><h3><a href="/careers/x/jobs/123/planner">Transit Planner Link will be opened in a flyout.</a></h3><ul><li>Reno, NV</li><li>Full-Time - $60,000.00 - $70,000.00 Annually</li></ul>Posted 1 week ago | Closes in 2 weeks</li></ul>'
    j,=A.parse_neogov(h); assert (j["official_job_id"],j["title"],j["location"],j["closes_text"],j["pay_max"])==("123","Transit Planner","Reno, NV","2 weeks",70000)
def test_detect():
    d=X.detect
    assert d('<a href="https://acme.wd5.myworkdayjobs.com/en-US/External/job/x">')["site"]=="External" and d('<a href="https://www.governmentjobs.com/careers/noaca">')==dict(ats="neogov",agency="noaca")
    assert d('<script src="https://boards.greenhouse.io/embed/job_board/js?for=acme">')["board"]=="acme" and d('<iframe src="https://careers-acme.icims.com/jobs/intro">')["base"]=="https://careers-acme.icims.com" and d("<p>nothing</p>") is None
def test_discover(monkeypatch):
    P={"https://a.org":'<title>Lehigh Valley</title><a href="/about/careers">Careers</a>',"https://a.org/about/careers":'<a href="https://www.governmentjobs.com/careers/lvts">Openings</a>',"https://b.org":"<title>Domain for sale</title>"}
    monkeypatch.setattr(X,"page",lambda u,js=False:(P[u.rstrip("/")],u)); e=dict(employer_name="Lehigh Valley Transportation Study",official_website="https://a.org")
    assert X.discover(e,False)[0]==dict(ats="neogov",agency="lvts")
    try: X.discover({**e,"official_website":"https://b.org"},False); assert 0
    except RuntimeError as x: assert "does not mention" in str(x)
def test_full_cycle(monkeypatch,tmp_path):
    for f in (R/"data").glob("*.json"): shutil.copy(f,tmp_path)
    monkeypatch.setattr(RUN,"D",tmp_path); L=lambda n:json.loads((tmp_path/n).read_text()); before={j["job_id"]:j for j in L("jobs.json")}; E0={e["employer_id"]:e for e in L("employers.json")}
    wid=next(j for j in before.values() if j["official_job_id"]=="7455592")
    def fake(e,conf,js,old):
        if e["employer_id"]=="waymo": return dict(ats="greenhouse",board="waymo"),[dict(official_job_id="7455592",title="Data Scientist",url="https://x/1",pay_min=1.0,pay_max=2.0,pay_unit="annual"),dict(official_job_id="9",title="Transportation Policy Researcher",url="https://x/9",location="San Francisco, CA"),dict(official_job_id="8",title="Transportation Planner",url="https://x/8",location="London, United Kingdom")],None
        raise RuntimeError("blocked")
    monkeypatch.setattr(RUN,"check",fake); monkeypatch.setattr(RUN,"still_open",lambda j:None); monkeypatch.setattr(RUN,"sweep_nation",lambda *a:None)
    m=RUN.run(js=False,now="2026-12-31T09:00:00Z"); J={j["job_id"]:j for j in L("jobs.json")}; E={e["employer_id"]:e for e in L("employers.json")}
    assert m["new"]==1 and m["failed"]==len(E0)-1 and set(E)==set(E0)
    n=[j for j in J.values() if j["job_id"] not in before]; assert len(n)==1 and n[0]["first_seen_at"]=="2026-12-31T09:00:00Z" and n[0]["state"]=="CA"
    k=J[wid["job_id"]]; assert k["salary_min"]==170000 and k["match"]==wid["match"] and k["last_verified"]=="2026-12-31T09:00:00Z"      # curated values survive
    assert J[next(i for i,j in before.items() if j["employer_id"]=="jpmorganchase")]["match"]["reasons"][0].startswith("Finances")
    for i,e in E.items():
        for f in("employer_type","subcategory","population_2010","group","employer_name"): assert e.get(f)==E0[i].get(f)
    assert E["boston-region" if "boston-region" in E else "mpo-25197300"]["search_status"].startswith("Searched")     # an earlier good check is not erased by one failure
    assert RUN.run(js=False,now="2026-12-31T10:00:00Z")["new"]==0
def test_api():
    with TestClient(app) as c: assert c.get("/").status_code==200 and len(c.get("/data/employers.json").json())==len(db.dataset("employers")) and c.get("/api/health").json()["ok"] and c.get("/data/meta.json").status_code==200 and c.get("/data/portals.json").status_code==404

def _site(pages):
    import http.server, threading
    class Q(http.server.BaseHTTPRequestHandler):
        def do_GET(s):
            b=pages.get(s.path.split("?")[0]); s.send_response(200 if b else 404); s.send_header("Content-Type","text/html"); s.end_headers(); s.wfile.write((b or "").encode())
        def log_message(s,*a): pass
    v=http.server.ThreadingHTTPServer(("127.0.0.1",0),Q); threading.Thread(target=v.serve_forever,daemon=True).start(); return f"http://127.0.0.1:{v.server_port}"
POST="<h1>x</h1><p>Full-time position. Qualifications: degree. Responsibilities: plans. Salary $90,000. Apply now.</p>"
def test_own_careers_page_and_new_systems():
    import pytest; from pipeline import adapters_extra as X
    u=_site({"/":"<p>Acme Regional Council</p><a href='/work-with-us'>Careers</a>","/work-with-us":"<a href='/j/1'>Senior Transportation Planner</a><a href='/j/2'>Office Manager</a>","/j/1":POST,"/j/2":POST,
             "/none":"<p>There are currently no openings.</p>","/other":"<p>Join us! We love planning.</p>","/admin":"<a href='/j/2'>Office Manager</a>"})
    c,src=X.discover(dict(employer_id="a",employer_name="Acme Regional Council",employer_type="MPO",official_website=u+"/"),False)
    assert c["ats"]=="generic" and [r["title"] for r in X.generic(c)]==["Senior Transportation Planner","Office Manager"]
    assert X.generic(dict(url=u+"/none"))==[] and [r["title"] for r in X.generic(dict(url=u+"/admin"))]==["Office Manager"]
    with pytest.raises(RuntimeError): X.generic(dict(url=u+"/other"))
    d=lambda h:X.detect(f'<a href="{h}">')
    assert d("https://recruiting2.ultipro.com/ABC1000/JobBoard/12345678-1234-1234-1234-123456789012/?q=")["ats"]=="ultipro"
    assert d("https://recruiting.paylocity.com/recruiting/jobs/All/12345678-1234-1234-1234-123456789012/Acme")["ats"]=="paylocity"
    assert d("https://apply.workable.com/acme/")["board"]=="acme" and d("https://acme.applytojob.com/apply")["ats"]=="jazzhr" and d("https://uta.peopleadmin.com/postings/1")["ats"]=="peopleadmin"

def test_page_opens():
    import pathlib, pytest; pw=pytest.importorskip("playwright.sync_api"); root=pathlib.Path(__file__).resolve().parents[1]
    with pw.sync_playwright() as p:
        try: b=p.chromium.launch()
        except Exception: pytest.skip("no browser")
        g=b.new_page(); err=[]; g.on("pageerror",lambda e:err.append(str(e)))
        g.route("http://page.test/**",lambda r:r.fulfill(path=str(root/("web/index.html" if r.request.url.endswith(("test/","#jobs")) else r.request.url.split("page.test/")[1].split("?")[0]))))
        g.goto("http://page.test/#jobs"); g.wait_for_selector("#jt",timeout=8000); assert not err; b.close()

def test_aviation_and_finance_rules():
    from pipeline import classify as C
    assert C.is_relevant("Analyst, Customer Experience Insights","","aviation") and not C.is_relevant("Analyst - Forecast Modeling","planning of spare parts forecasting","aviation")
    assert C.is_relevant("Senior Data Scientist","","finance_pt") and not C.is_relevant("Senior Software Engineer","","finance_pt") and not C.is_relevant("Senior Data Scientist","")

def test_more_systems_and_discovery():
    from pipeline import adapters_extra as X, classify as C
    d=lambda h,me=None:X.detect(f'<a href="{h}">',"",me)
    assert d("https://ab.csod.com/ux/ats/careersite/4/home?c=ab")["c"]=="ab" and d("https://ab.taleo.net/careersection/ex/jobsearch.ftl")["section"]=="ex"
    assert d("https://recruitingbypaycor.com/career/CareerHome.action?clientId=8a78")["ats"]=="paycor"
    X.TAKEN['{"ats": "greenhouse", "board": "other"}']="someone"; assert d("https://boards.greenhouse.io/other","me") is None and d("https://boards.greenhouse.io/other","someone"); X.TAKEN.clear()
    u=_site({"/":"<p>INCOG serves Tulsa</p>","/sitemap.xml":"<urlset><url><loc>BASE/about/careers</loc></url></urlset>","/list":"<a href='/j/1'>Office Manager</a><a href='/list2'>Next</a>","/list2":"<a href='/j/2'>Senior Transportation Planner</a>","/j/1":POST,"/j/2":POST,"/about/careers":"<a href='/j/2'>Senior Transportation Planner</a>"})
    assert X.named(dict(employer_name="Indian Nations Council of Governments",official_website="https://www.incog.org"),"<p>INCOG serves Tulsa</p>")
    assert {r["title"] for r in X.generic(dict(url=u+"/list"))}=={"Office Manager","Senior Transportation Planner"}
    assert C.is_relevant("Survey Methodologist","","general") and not C.is_relevant("Transportation Supervisor","","freight") and C.is_relevant("Network Planning Manager","","freight")

def test_board_belongs_to_the_employer_and_titles_are_clean():
    from bs4 import BeautifulSoup
    from pipeline import adapters_extra as X, records as R, classify as C
    nyc=dict(employer_name="New York City Department of Transportation",employer_type="Local Government",state="NY",official_website="https://nyc.gov/dot")
    assert not X.owns(nyc,dict(ats="dejobs",base="https://cuny.jobs"))
    assert X.owns(dict(employer_name="Colorado Department of Transportation",employer_type="State Government",state="CO"),dict(ats="neogov",agency="colorado"))
    a=BeautifulSoup("<a><h3>Transportation Planner</h3><span>On-call</span><span>Chicago, IL</span></a>","html.parser").a
    assert X.label(a)==("Transportation Planner","Chicago, IL")
    assert R.town("Programming Houston")=="Houston" and R.town("East Boston")=="East Boston"
    for t in["Roadway Engineer - Transportation Market","Senior Vertical Transportation Consultant","Senior Consultant - Tax Mobility"]: assert not C.is_relevant(t)
    for t in["Planner - Transportation Market","Roadway Safety Planner, Transportation","Survey Methodologist, Travel Survey"]: assert C.is_relevant(t,"","general")
