"""Search over EVERY employer in data/employers.json:  python -m pipeline.run [--limit N] [--only id ...] [--no-js] [--workers 8]
The JSON files are the source of truth, so edits made to them (which employers are listed, their types, populations, curated scores
and text) are kept. The run only changes search results, live fields of a job, and jobs it added itself."""
import argparse, collections, datetime as dt, json, os, pathlib, re, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pipeline import classify as C; from pipeline import adapters as A; from pipeline.adapters import ADAPTERS, get, parse_neogov; from pipeline import adapters_extra as X; from pipeline.records import build, key, norm, in_us, spot, CITY, FOREIGN as A_FOREIGN
D=pathlib.Path(__file__).resolve().parents[1]/"data"
class Obj:                                   # attribute view of an employer record, as records.build expects
    def __init__(s,e): s.e=e
    def __getattr__(s,n): return s.e.get(n)
def load(n,default=None): p=D/n; return json.loads(p.read_text()) if p.exists() else default
def dump(n,rows): (D/n).write_text("[\n"+",\n".join(json.dumps(r,ensure_ascii=False) for r in rows)+"\n]\n" if isinstance(rows,list) else json.dumps(rows,ensure_ascii=False,indent=1)+"\n")
FED={"us-department-of-transportation":"Department of Transportation","us-department-of-energy":"Department of Energy","turner-fairbank-highway-research-center":"Federal Highway","volpe-national-transportation-systems-center":"Volpe","office-of-the-assistant-secretary-for-research-and-technology":"Research and Technology","us-army-corps-of-engineers":"Army Corps of Engineers"}
COMPLETE={"greenhouse","lever","clearcompany","ashby","bamboohr","jobvite","ultipro","paylocity","workable","recruitee","breezy","jazzhr"}      # the whole board is read, so an absent job really is gone
TRACKS=dict(general=X.KEYWORDS+["survey methodologist"],freight=["data scientist","operations research","network planning","economist","transportation planning"],aviation=["customer insights","survey","data scientist","operations research","network planning","forecasting","research scientist","economist"],finance_pt=["data scientist","analytics","economist","research","Portuguese"],finance=X.KEYWORDS+["Portuguese","Brazil"])
def tune(c,e):
    t=e.get("track")
    if not t: return c
    if c["ats"] in("workday","csod","taleo","clinch","google","dejobs","successfactors","icims","phenom","avature","eightfold","oracle","peopleadmin"): c={**c,"queries":TRACKS[t]}
    return {**c,"track":t}
def check(e,conf,js,old):
    """Returns (config, raw postings). Tries the remembered portal first and rediscovers it once if that fails."""
    if e["employer_type"]=="Federal Government" and js: c=dict(ats="usajobs_web",agency_name=FED.get(e["employer_id"],e["employer_name"])); return c,ADAPTERS["usajobs_web"](c),None
    c=conf.get(e["employer_id"]); src=None
    if c:
        try: c=tune(c,e); return c,ADAPTERS[c["ats"]](c),None
        except Exception as x:
            first=x
            if "stopped answering" in str(x) or not(e.get("official_website") or e.get("careers_url")): raise
    starts=[]; err=None
    for g in HINTS.get(e["employer_id"],[]):
        if "not" in g: continue
        if "start" in g: starts.append(g["start"]); continue
        g=dict(g)
        try:
            if g["ats"]=="neogov" and not X.named(e,get(f"https://www.governmentjobs.com/careers/{g['agency']}").text): continue
            g=tune(g,e); r=ADAPTERS[g["ats"]](g)
            if r or g["ats"]=="generic": return g,r,None
        except Exception as x: err=err or x
    n,src=X.discover(e,js,starts)
    n=tune(n,e)
    if n==c: raise first
    if not X.owns(e,n) or any(g.get("not") and g["not"] in json.dumps(n) for g in HINTS.get(e["employer_id"],[])): raise RuntimeError("The job board linked from the official website belongs to another organization")
    return n,ADAPTERS[n["ats"]](n),src
def still_open(j):
    """For boards that can only be searched by keyword: open the posting itself before calling it gone."""
    try:
        if not X.allowed(j["official_application_url"]): return None
        r=get(j["official_application_url"]); t=X.text(r.text).lower()
        if re.search(r"no longer (available|accepting|posted|open)|position has been filled|page you requested cannot be found|job (is )?closed|posting has expired",t): return False
        return True if j["official_job_title"][:25].lower() in t else None
    except Exception as x: return False if getattr(getattr(x,"response",None),"status_code",0) in(404,410) else None
HINTS=load("hints.json",{})      # addresses worth trying first; each is used only if it answers with postings
def strict(e): return e.get("track") in("aviation","finance_pt") or e.get("worldwide") or e["employer_type"] in("International Organization","Development Bank")
def wanted(raw,e):
    d=raw.get("_text") or raw.get("description") or ""
    m=re.search(r"/job/(.+)",raw["url"]); w=re.sub(r"\W+","-",raw["title"]).strip("-")[:12]      # some addresses start with the city
    if m and not raw.get("location") and w and w in m[1]: 
        c=m[1].split(w)[0].replace("-"," ").strip()
        if A_FOREIGN.search(c): return False
        if c in CITY: raw["location"]=f"{c}, {CITY[c]}"
    if not raw.get("location") and d: raw["location"]=spot(d)
    loc=raw.get("location")
    if not loc and d and not in_us(d[:3000]): return False
    if strict(e): ok=in_us(loc,True) if loc else in_us(d,True)
    else: ok=in_us(loc)
    return ok and C.is_relevant(raw["title"],d,e.get("track"))
KNOWN=set()
def enrich(e,r):
    """Open each promising new posting once, to read pay, degree, visa and language from the employer's own text."""
    n=0
    for raw in r[1]:
        d=raw.get("description") or ""
        if len(d)>400: raw["_text"]=d; continue
        if n>=25 or (e["employer_id"],norm(raw["official_job_id"])) in KNOWN or C.EXCLUDE.search(raw["title"]): continue
        if not(C.is_relevant(raw["title"],"",e.get("track")) or C.FAMILY.search(raw["title"]) or e.get("track")=="finance" and C.FIN.search(raw["title"])) or (raw.get("location") and not in_us(raw["location"])): continue
        n+=1
        try: t=X.detail(raw,r[0])
        except Exception: continue
        if t: raw["_text"]=t; raw["description"]=raw.get("description") or t[:1500]; [raw.setdefault(k,v) for k,v in X.pay(t).items()]
PROGRESS=dict(running=False,done=0,total=0)
def run(*a,**k):
    if PROGRESS['running']: raise RuntimeError('A search is already running')
    PROGRESS.update(running=True,done=0,total=0)
    try: return _run(*a,**k)
    finally: PROGRESS['running']=False
def _run(only=None,limit=None,js=True,workers=8,now=None,failed=False,shard=None,merge=None):
    now=now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"); today=dt.date.fromisoformat(now[:10])
    E=load("employers.json"); J={j["job_id"]:j for j in load("jobs.json")}; conf=load("portals.json",{}); hist=load("search_history.json",[]); meta=load("meta.json",{})
    by={e["employer_id"]:e for e in E}     # rules get better over time: drop earlier automatic finds that no longer pass
    J={i:j for i,j in J.items() if j.get("classified_by")!="title rules" or j["employer_id"] in by and C.is_relevant(j["official_job_title"],j.get("description") or "",by[j["employer_id"]].get("track")) and (j.get("state") or in_us(j.get("location_note") or (j.get("description") or "")[:3000]))}
    todo=[e for e in E if (not only or e["employer_id"] in only) and (not failed or not e["search_status"].startswith("Searched") or e.get("last_error"))][:limit]; todo.sort(key=lambda e:e.get("last_checked") or ""); res={}; t0=time.time(); PROGRESS['total']=len(todo)
    from collections import Counter
    cfgs=[(i,json.dumps({a:b for a,b in c.items() if a in("ats","host","base","board","tenant")},sort_keys=True)) for i,c in conf.items() if c["ats"] in("workday","icims","ultipro","oracle","greenhouse","lever") ]; many=Counter(k for _,k in cfgs); X.TAKEN.clear(); X.TAKEN.update({k:i for i,k in cfgs if many[k]==1})
    KNOWN.clear(); KNOWN.update((j["employer_id"],norm(j["official_job_id"])) for j in J.values() if j.get("evidence")=="full" or j.get("classified_by")!="title rules")
    def one(e):
        X.budget(420)
        try: r=check(e,conf,js,None); enrich(e,r); res[e["employer_id"]]=("ok",*r)
        except Exception as x: res[e["employer_id"]]=("fail",re.sub(r"\s+"," ",f"{x}" or type(x).__name__)[:220],None,None)
        finally: PROGRESS['done']=len(res); print(f"{len(res)}/{len(todo)} {e['employer_name'][:50]}: {res[e['employer_id']][0]} {len(res[e['employer_id']][2] or []) if res[e['employer_id']][0]=='ok' else res[e['employer_id']][1][:90]}",flush=True)
    if merge:                      # results collected by parallel machines
        for f in pathlib.Path(merge).rglob("shard-*.jsonl"):
            for l in f.read_text().splitlines():
                i,v=json.loads(l); res[i]=tuple(v)
        for e in todo: res.setdefault(e["employer_id"],("fail","The site was too slow to finish reading",None,None))
    else:
        if shard:
            k,n=map(int,shard.split("/")); todo=todo[k::n]; out=open(D/f"shard-{k}.jsonl","w"); lock=threading.Lock(); do=one
            def one(e):
                do(e)          # a later line for the same employer replaces the earlier one
                with lock: out.write(json.dumps([e["employer_id"],res[e["employer_id"]]])+"\n"); out.flush()
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(one,todo))
            again=[e for e in todo if res[e["employer_id"]][0]=="fail" and re.search(r"429|timed out|Max retries|slow to finish|stopped answering|did not answer",res[e["employer_id"]][1])]
            if again and (shard or not only): print("Trying again after a pause:",len(again),flush=True); time.sleep(150); A.reset(); list(ex.map(one,again))
            for _ in range(workers): ex.submit(lambda:(X.close_browser(),time.sleep(.2)))
        if shard: return dict(shard=shard,read=len(res))
    new=[];closed=[]
    def put(raw,e):
        k={norm(j["official_job_id"]):j for j in J.values() if j["employer_id"]==e["employer_id"]}; o=k.get(norm(raw["official_job_id"])) or next((j for j in k.values() if j["official_application_url"].split("?")[0].rstrip("/")==raw["url"].split("?")[0].rstrip("/") and "?" not in raw["url"]),None)
        if not o and not wanted(raw,e): return None
        if o: raw={**raw,"official_job_id":o["official_job_id"]}
        elif raw.get("application_deadline") and raw["application_deadline"]<now[:10]: return None
        n=build(raw,Obj(e),now,o)
        if not o: n["first_seen_at"]=now; new.append(n["job_id"])
        J[n["job_id"]]=n; return n["job_id"]
    def shut(j): j.update(verification_override="Closed / Expired",verification_status="Closed / Expired",date_closed=now[:10],status_note="Confirmed gone by the search."); closed.append(j["job_id"])
    need=[j for j in J.values() if j.get("verification_override")!="Closed / Expired" and j["employer_id"] in res and not(res[j["employer_id"]][0]=="ok" and res[j["employer_id"]][1]["ats"] in COMPLETE)]
    with ThreadPoolExecutor(8) as ex: seen_open=dict(zip([j["job_id"] for j in need],ex.map(still_open,need)))
    for e in todo:
        st,a,raws,src=res[e["employer_id"]]; live=[j for j in J.values() if j["employer_id"]==e["employer_id"] and j.get("verification_override")!="Closed / Expired"]
        if st=="fail":
            keep=e["search_status"].startswith("Searched"); e["last_failed"]=now
            hist.append(dict(employer_id=e["employer_id"],search_timestamp=now,search_success=False,errors=a))
            if not keep: e.update(search_status="Search unsuccessful",search_note=a,last_checked=now)
            else: e["last_error"]=a          # an earlier good check stays visible, with its own date
            touched=set()
        else:
            conf[e["employer_id"]]=a; touched={put(r,e) for r in raws}-{None}; e.pop("last_error",None); e.pop("last_failed",None)
            if src: e["careers_url"]=src
            e.update(ats_provider=e.get("ats_provider") or {"neogov":"NEOGOV","usajobs_web":"USAJOBS","icims":"iCIMS","bamboohr":"BambooHR","generic":"Own website","csod":"Cornerstone","taleo":"Taleo","clinch":"PageUp","paycor":"Paycor","google":"Own website","adp":"ADP","ultipro":"UKG"}.get(a["ats"],a["ats"].title()),link_checked=True,last_checked=now)
            hist.append(dict(employer_id=e["employer_id"],search_timestamp=now,search_success=True,search_result_count=len(raws)))
            e["_n"]=len(raws)
        for j in live:
            if j["job_id"] in touched: continue
            if st=="ok" and a["ats"] in COMPLETE: shut(j); continue
            s=seen_open.get(j["job_id"])
            if s is False: shut(j)
            elif s: j["last_verified"]=now; j.pop("verification_override",None)
    # one record per job: same address under two employers, or the same title posted for many cities
    LAST=["us-department-of-transportation","national-academies-of-sciences-engineering-and-medicine","remix-by-via","transystems","mpo-18197501"]; auto=lambda j:j.get("classified_by")=="title rules"
    urls={}
    for j in sorted(J.values(),key=lambda j:(auto(j),j["employer_id"] in LAST,j["job_id"])):
        u=j["official_application_url"].split("&utm")[0]
        if u in urls and auto(j) and urls[u]!=j["employer_id"]: J.pop(j["job_id"])
        else: urls[u]=j["employer_id"]
    grp=collections.defaultdict(list)
    for j in J.values():
        if j.get("verification_override")!="Closed / Expired": grp[(j["employer_id"],re.sub(r"\W+"," ",re.sub(r"\(.*?\)|- (Multiple|Various).*","",j["official_job_title"])).lower().strip())].append(j)
    for g in grp.values():
        g.sort(key=lambda j:(auto(j),j.get("first_seen_at") or j.get("first_seen") or "",j["job_id"])); a=g[0]; rest=[j for j in g[1:] if auto(j)]
        if rest and auto(a):
            a["other_locations"]=sorted({", ".join(filter(None,[j.get("city"),j.get("state")])) for j in rest}-{"",", ".join(filter(None,[a.get("city"),a.get("state")]))}|set(a.get("other_locations") or []))[:60]
            for j in rest: J.pop(j["job_id"])
    new=[i for i in new if i in J]
    def finish():
        for j in J.values(): j["verification_status"]=C.status(j,today)
        cnt=collections.Counter(j["employer_id"] for j in J.values() if j["verification_status"] in("Verified Open","Closing Soon"))
        for e in E:
            n=cnt[e["employer_id"]]; e["open_count"]=n; r=e.pop("_n",None)
            if r is not None: e["search_note"]=f"{r} {'posting' if r==1 else 'postings'} returned by the official portal; {n} relevant and open."
            if n: e["search_status"]="Searched: relevant openings found"
            elif e["search_status"].startswith("Searched") or r is not None: e["search_status"]="Searched: no relevant openings"
    def save():
        nonlocal new
        finish(); new=[i for i in new if i in J]
        ok=sum(v[0]=="ok" for v in res.values())
        meta.update(last_run=now,checked=ok,failed=len(todo)-ok,new=len(new),closed=len(closed),minutes=round((time.time()-t0)/60,1))
        if not only and not limit and not failed: meta["last_full_run"]=now
        meta["runs"]=([dict(at=now,checked=ok,failed=len(todo)-ok,new=len(new),closed=len(closed))]+meta.get("runs",[]))[:60]
        dump("employers.json",E); dump("jobs.json",list(J.values())); dump("portals.json",conf); dump("search_history.json",hist[-8000:]); dump("meta.json",meta)
    base=list(meta.get("runs",[])); save()                                # what was read is safe before the slower national search
    if not only and not limit and not failed: meta["runs"]=base; sweep_nation(E,J,put,now); save()
    return meta
def sweep_nation(E,J,put,now):
    """GovernmentJobs national search: catches public employers whose own board is unknown. New cities and counties are added;
    MPOs and councils missing from the directory are not, because that list was deliberately cut to the largest ones."""
    nm=lambda s:re.sub(r"[^a-z]+"," ",s.lower()).strip(); idx={nm(e["employer_name"]):e for e in E}; state={e["state"]:e for e in E if e.get("subcategory")=="State DOT"}
    for q in ["transportation planner","travel demand","transportation modeler","transit planner","senior transportation","transportation analyst","transportation engineer","transportation planning manager","mobility","traffic engineer"]:
        for p in(1,2,3):
            try: r=get("https://www.governmentjobs.com/jobs",params=dict(keyword=q,page=p))
            except Exception as x: print("national sweep stopped:",q,p,str(x)[:120]); return
            s=X.BeautifulSoup(r.text,"html.parser")
            for h in s.find_all("h3"):
                a=h.find("a",href=re.compile(r"/jobs/\d+-\d/"))
                if not a: continue
                b=h
                for _ in range(4):
                    if "|" in b.get_text(" ") or "$" in b.get_text(" "): break
                    b=b.parent
                t=[x for x in b.get_text("\n",strip=True).split("\n") if x and x not in("New","Featured","Save job")]; ttl=re.sub(r"\s*(Featured|New)?\s*(Job)?\s*Link will be opened.*","",a.get_text(" ",strip=True)); rest=[x for x in t if ttl not in x and "Link will" not in x and "New Job" not in x]
                if len(rest)<2 or not C.is_relevant(ttl) or not X.JOBWORD.search(ttl): continue
                name,loc=rest[0],rest[1]; e=idx.get(nm(name)); m=re.match(r"(?:State|Commonwealth) of (.+?)(?: \(|$)",name)
                if not e and m:
                    from pipeline.records import STATES; e=state.get(STATES.get(m[1]))
                    if e and not re.search("transport|transit|traffic|highway|mobility",ttl,re.I): continue
                if not e:
                    if not re.match(r"(City|Town|County|Village|Borough)\b|.*\b(County|City)\b",name) or re.search("council|MPO|planning|school|college",name,re.I): continue
                    from pipeline.records import place; st=(re.search(r",\s*([A-Z]{2})\b",loc) or [0,None])[1]
                    if not st: continue
                    e=dict(employer_id=re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")+("" if name in idx else "-"+st.lower()),employer_name=name,employer_type="Local Government",group="Government & Public Agencies",subcategory="City or county",state=st,careers_url="https://www.governmentjobs.com",ats_provider="NEOGOV",search_status="Searched: relevant openings found",search_note="Found through the national GovernmentJobs search; the employer's own board has not been read in full.",last_checked=now,link_checked=True,open_count=0)
                    if any(x["employer_id"]==e["employer_id"] for x in E): e=next(x for x in E if x["employer_id"]==e["employer_id"])
                    else: E.append(e)
                    idx[nm(name)]=e
                line=" ".join(rest); c=re.search(r"Closes in (\d+ \w+)",line); i=re.search(r"/jobs/(\d+-\d)/",a["href"])[1]
                if any(norm(j["official_job_id"])==norm(i) and j["employer_id"]!=e["employer_id"] for j in J.values()): continue
                if put(dict(official_job_id=i,title=ttl,url="https://www.governmentjobs.com"+a["href"].split("?")[0],location=re.sub(r" - Flexible/Hybrid","",loc),closes_text=c[1] if c else None,work_arrangement="Hybrid" if "Flexible/Hybrid" in line else None,**X.pay(line)),e) and not e["search_status"].startswith("Searched"): e.update(search_status="Searched: relevant openings found",last_checked=now,search_note="Found through the national GovernmentJobs search; the employer's own board has not been read in full.")
if __name__=="__main__":
    a=argparse.ArgumentParser(); a.add_argument("--only",nargs="*"); a.add_argument("--limit",type=int); a.add_argument("--failed",action="store_true"); a.add_argument("--shard"); a.add_argument("--merge"); a.add_argument("--no-js",action="store_true"); a.add_argument("--workers",type=int,default=8); x=a.parse_args(); print({k:v for k,v in run(x.only,x.limit,not x.no_js,x.workers,failed=x.failed,shard=x.shard,merge=x.merge).items() if k!="runs"})
