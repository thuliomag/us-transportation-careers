"""More hiring systems, plus discovery: official website -> careers page -> hiring system.
Never works around a block: robots.txt, 401/403/429 and human checks all end as an error, which is recorded as "Search unsuccessful"."""
import functools, html as H, json, os, re, threading, time, urllib.robotparser as rp
from urllib.parse import urljoin, urlparse, parse_qs, quote
import requests; from bs4 import BeautifulSoup
from pipeline.adapters import UA, get, text, pay, ADAPTERS, parse_neogov
from pipeline import classify as C
from pipeline import records as R
KEYWORDS=["transportation","mobility","transit","traffic","travel demand"]
JOBWORD=re.compile(r"planner|engineer|analyst|manager|model(l)?er|scientist|director|specialist|coordinator|researcher|research|postdoc|economist|associate|fellow|\blead\b|administrator|consultant|professor|officer",re.I)
WALL=re.compile(r"verify (that )?you are (a )?human|just a moment|access denied|request was blocked|captcha|unusual traffic",re.I)
@functools.lru_cache(maxsize=4000)
def robots(origin):
    r=rp.RobotFileParser()
    try:
        x=requests.get(origin+"/robots.txt",headers=UA,timeout=15); r.parse(x.text.splitlines() if x.ok else [])
    except requests.RequestException: r.parse([])
    return r
def allowed(u): p=urlparse(u); return robots(f"{p.scheme}://{p.netloc}").can_fetch("transport-careers",u)
# --- optional rendering for pages that build their list in the browser
_loc=threading.local()
def render(u):
    from playwright.sync_api import sync_playwright
    if not getattr(_loc,"b",None): _loc.p=sync_playwright().start(); _loc.b=_loc.p.chromium.launch(executable_path=os.getenv("CHROME_PATH") or None,args=["--no-sandbox"])
    g=_loc.b.new_page(user_agent=None); g.set_default_timeout(20000)
    try:
        r=g.goto(u,timeout=35000,wait_until="domcontentloaded")
        try: g.wait_for_load_state("networkidle",timeout=12000)
        except Exception: pass
        g.wait_for_timeout(1500)
        if r and r.status in(401,403,429): raise RuntimeError(f"HTTP {r.status}")
        return g.content()+"".join(f"<a href='{H.escape(f.url)}'>frame</a>"+(f.content() if f.url.startswith("http") else "") for f in g.frames[1:]),g.url
    finally: g.close()
def close_browser():
    if getattr(_loc,"b",None): _loc.b.close(); _loc.p.stop(); _loc.b=None
from pipeline.adapters import waited
def budget(sec): _loc.end=time.time()+sec; waited.s=0
def late(): return time.time()>getattr(_loc,"end",9e18)+getattr(waited,"s",0)      # time spent queueing politely does not count
_req=requests.Session.request
def _timed(self,method,url,**k):
    if late(): raise RuntimeError("The site was too slow to finish reading")
    return _req(self,method,url,**k)
requests.Session.request=_timed
def page(u,js=False):
    if late(): raise RuntimeError("The site was too slow to finish reading")
    if not allowed(u): raise RuntimeError("robots.txt asks robots not to read this page")
    if js: h,f=render(u)
    else: r=get(u); h,f=r.text,r.url
    if WALL.search(text(h)[:600]): raise RuntimeError("The site asks for a human check or blocks robots")
    return h,f

def label(a):
    """(title, place) of a job link. Many sites put title, place and job type inside the same link, as separate pieces."""
    g=a.find(["h1","h2","h3","h4","h5","h6"]); parts=[re.sub(r"\s+"," ",x) for x in a.stripped_strings]; whole=re.sub(r"\s+"," ",a.get_text(" ",strip=True))
    t=re.sub(r"\s+"," ",g.get_text(" ",strip=True)) if g else next((x for x in parts if len(x)>5 and C.ROLE.search(x)),"") if len(parts)>1 else whole
    if len(t)<6 or not C.ROLE.search(t) or (not g and len(parts)>1 and not any(R.SPOT.search(x) or re.fullmatch(r"(?i)(full|part)[- ]?time|remote|hybrid|location\W*|career area\W*.*",x) for x in parts if x!=t)): return whole,None
    rest=" ; ".join(x for x in parts if x not in t); m=R.SPOT.search(rest); return t,m and f"{m[1]}, {R.STATES.get(m[2],m[2])}"
def links(h,base,pattern):
    """Every anchor whose address matches; the link text is the job title."""
    out={}
    for a in BeautifulSoup(h,"html.parser").find_all("a",href=True):
        m=re.search(pattern,a["href"]); t,place=label(a)
        if not m or len(t)<6 or t.lower() in("apply now","view job","read more","learn more","apply"): continue
        box=a.find_parent(["tr","li","article"]); out.setdefault(m[1],dict(official_job_id=m[1],title=t[:200],url=urljoin(base,a["href"]).split("?")[0] if "?" in a["href"] and m[1] in a["href"].split("?")[0] else urljoin(base,a["href"]),location=place,**pay(box.get_text(" ",strip=True) if box else "")))
    return out
def by_keyword(c,make,pattern,js=False):
    out={}
    for q in c.get("queries",KEYWORDS): h,f=page(make(q),js); out.update({k:v for k,v in links(h,f,pattern).items() if k not in out})
    return list(out.values())
def successfactors(c): return by_keyword(c,lambda q:f"{c['base']}/search/?q={quote(q)}",r"/job/[^\"']*?/(\d{6,})/?")
def icims(c): return by_keyword(c,lambda q:f"{c['base']}/jobs/search?ss=1&searchKeyword={quote(q)}&in_iframe=1",r"/jobs/(\d+)/")
def jobvite(c): h,f=page(f"https://jobs.jobvite.com/{c['board']}/jobs"); return list(links(h,f,r"/job/(\w+)").values())
def clearcompany(c): h,f=page(f"https://apply.clearcompany.com/{c['board']}?noheader=False",True); return list(links(h,f,r"[?&]jobId=([\w-]+)").values())
def ashby(c):
    return [dict(official_job_id=j["id"],title=j["title"],url=j["jobUrl"],location=j.get("location"),description=j.get("descriptionPlain",""),date_posted=(j.get("publishedAt") or "")[:10] or None,**pay(((j.get("compensation") or {}).get("compensationTierSummary") or ""),False))
            for j in get(f"https://api.ashbyhq.com/posting-api/job-board/{c['board']}",params={"includeCompensation":"true"}).json()["jobs"]]
def bamboohr(c): return [dict(official_job_id=str(j["id"]),title=j["jobOpeningName"],url=f"https://{c['board']}.bamboohr.com/careers/{j['id']}",location=", ".join(filter(None,[(j.get("location") or {}).get("city"),(j.get("location") or {}).get("state")]))) for j in get(f"https://{c['board']}.bamboohr.com/careers/list").json()["result"]]
def oracle(c):
    out={}
    for q in c.get("queries",KEYWORDS):
        d=get(f"https://{c['host']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList&finder=findReqs;siteNumber={c['site']},limit=100,keyword=%22{quote(q)}%22,sortBy=RELEVANCY").json()
        for j in (d.get("items") or [{}])[0].get("requisitionList",[]): out[str(j["Id"])]=dict(official_job_id=str(j["Id"]),title=j["Title"],url=f"https://{c['host']}/hcmUI/CandidateExperience/en/sites/{c['site']}/job/{j['Id']}",location=j.get("PrimaryLocation"),date_posted=(j.get("PostedDate") or "")[:10] or None)
    return list(out.values())
@functools.lru_cache(maxsize=64)
def _usa(q):
    out=[]; h,_=page("https://www.usajobs.gov/search/results/?k="+quote(q),True)
    for a in BeautifulSoup(h,"html.parser").find_all("a",href=re.compile(r"/job/\d+")):
        b=a.find_parent(["h2","h3"]); b=b and b.parent and b.parent.parent
        if not b: continue
        t=b.get_text(" | ",strip=True); m=re.search(r"Open (\d\d)/(\d\d)/(\d{4}) to (\d\d)/(\d\d)/(\d{4})",t); p=re.search(r"Starting at \$([\d,]+) Per year",t)
        out.append((t,dict(official_job_id=re.search(r"/job/(\d+)",a["href"])[1],title=a.get_text(" ",strip=True),url=urljoin("https://www.usajobs.gov",a["href"]),location=next((x for x in t.split(" | ") if re.search(r", [A-Z][a-z]+",x) and "Department" not in x),None),
            date_posted=f"{m[3]}-{m[1]}-{m[2]}" if m else None,application_deadline=f"{m[6]}-{m[4]}-{m[5]}" if m else None,**(dict(pay_min=float(p[1].replace(",","")),pay_unit="annual",pay_note="Starting pay; maximum not shown in the listing") if p else {}))))
    if not out and "jobs" not in text(h).lower(): raise RuntimeError("USAJOBS results did not load")
    return out
def usajobs_web(c):
    out={}
    for q in ["transportation planner","transportation","highway","transit","traffic safety","mobility","freight","travel demand"]:
        for t,j in _usa(q):
            if c["agency_name"].lower() in t.lower(): out[j["official_job_id"]]=j
    return list(out.values())
def ultipro(c):
    r=requests.post(f"https://{c['host']}/{c['tenant']}/JobBoard/{c['board']}/JobBoardView/LoadSearchResults",headers=UA,timeout=30,json={"opportunitySearch":{"Top":300,"Skip":0,"QueryString":"","OrderBy":[],"Filters":[]},"matchCriteria":{"PreferredJobs":[],"Educations":[],"LicenseAndCertifications":[],"Skills":[],"hasNoLicenses":False,"SkippedSkills":[]}}); r.raise_for_status(); out=[]
    for j in r.json()["opportunities"]:
        a=((j.get("Locations") or [{}])[0].get("Address") or {}); out.append(dict(official_job_id=j["Id"],title=j["Title"],url=f"https://{c['host']}/{c['tenant']}/JobBoard/{c['board']}/OpportunityDetail?opportunityId={j['Id']}",location=", ".join(filter(None,[a.get("City"),(a.get("State") or {}).get("Code")])) or None,description=text(j.get("BriefDescription")),date_posted=(j.get("PostedDate") or "")[:10] or None))
    return out
def paylocity(c):
    h,f=page(f"https://recruiting.paylocity.com/recruiting/jobs/All/{c['board']}/x"); m=re.search(r"window\.pageData\s*=\s*(\{.*?\});?\s*</script>",h,re.S)
    if not m: raise RuntimeError("The Paylocity board could not be read")
    return [dict(official_job_id=str(j["JobId"]),title=j["JobTitle"],url=f"https://recruiting.paylocity.com/Recruiting/Jobs/Details/{j['JobId']}",location=j.get("LocationName"),date_posted=(j.get("PublishedDate") or "")[:10] or None) for j in json.loads(m[1]).get("Jobs",[])]
def workable(c): return [dict(official_job_id=j["shortcode"],title=j["title"],url=j["url"],location=", ".join(filter(None,[j.get("city"),j.get("state"),j.get("country")])),date_posted=j.get("published_on")) for j in get(f"https://apply.workable.com/api/v1/widget/accounts/{c['board']}").json()["jobs"]]
def recruitee(c): return [dict(official_job_id=str(j["id"]),title=j["title"],url=j["careers_url"],location=j.get("location"),description=text(j.get("description"))) for j in get(f"https://{c['board']}.recruitee.com/api/offers/").json()["offers"]]
def breezy(c): return [dict(official_job_id=j["id"],title=j["name"],url=j["url"],location=(j.get("location") or {}).get("name"),date_posted=(j.get("published_date") or "")[:10] or None) for j in get(f"https://{c['board']}.breezy.hr/json").json()]
def jazzhr(c): h,f=page(f"https://{c['board']}.applytojob.com/apply"); return list(links(h,f,r"/apply/(\w{8,})/").values())
def peopleadmin(c): return by_keyword(c,lambda q:f"{c['base']}/postings/search?query={quote(q)}",r"/postings/(\d+)")
def phenom(c): return by_keyword(c,lambda q:f"{c['base']}/search-results?keywords={quote(q)}",r"/job/([\w-]+)/",True)
def avature(c): return by_keyword(c,lambda q:f"{c['base']}/SearchJobs/{quote(q)}",r"/JobDetail/[^\"']*?/?(\d+)/?$")
def eightfold(c):
    out={}
    for q in c.get("queries",KEYWORDS):
        for j in get(f"https://{c['host']}/api/apply/v2/jobs",params=dict(domain=c["domain"],query=q,num=50,location="United States")).json().get("positions",[]): out[str(j["id"])]=dict(official_job_id=str(j["id"]),title=j["name"],url=j.get("canonicalPositionUrl") or f"https://{c['host']}/careers/job/{j['id']}",location=j.get("location"))
    return list(out.values())
def adp(c):
    d=get("https://workforcenow.adp.com/mascsr/default/careercenter/public/events/staffing/v1/job-requisitions",params={"cid":c["cid"],"ccId":c["cc"],"lang":"en_US","locale":"en_US","$top":"100"},headers={"Accept":"application/json"}).json(); base=f"https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid={c['cid']}&ccId={c['cc']}&lang=en_US"
    return [dict(official_job_id=str(j["itemID"]),title=j["requisitionTitle"],url=f"{base}&jobId={j.get('customFieldGroup',{}).get('stringFields',[{}])[0].get('stringValue') or j['itemID']}",location=re.sub(r", US$","",((((j.get("requisitionLocations") or [{}])[0].get("nameCode") or {}).get("shortName")) or "")) or None,date_posted=(j.get("postDate") or "")[:10] or None) for j in d.get("jobRequisitions",[])]
def dejobs(c): return [tidy(j) for j in _dejobs(c)]
def tidy(j):
    """These sites run title, number and place together; the address holds the place on its own."""
    m=re.search(r"\.jobs/([a-z0-9-]+?)-([a-z]{2,3})/[^/]+/[0-9A-Fa-f]{32}",j["url"])
    if m:
        city=m[1].replace("-"," ").title(); j["location"]=f"{city}, {m[2].upper()}"; t=re.sub(r"\s*,\s*[A-Z]{2,3}$","",j["title"]); n=len(city)
        if re.sub(r"\W","",t[-n:]).lower()==re.sub(r"\W","",city).lower(): t=t[:-n]
        j["title"]=re.sub(r"\s*(Req ?id|Requisition).*$|\s*\([^)]*\)\s*$","",t,flags=re.I).strip(" ,-–")
    return j
def _dejobs(c): return by_keyword(c,lambda q:f"{c['base']}/jobs/?q={quote(q)}",r"/([0-9A-Fa-f]{32})/job",True)
def csod(c): return by_keyword(c,lambda q:f"https://{c['host']}/ux/ats/careersite/{c['site']}/home?c={c['c']}&sq={quote(q)}",r"/requisition/(\d+)",True)
def taleo(c): return by_keyword(c,lambda q:f"https://{c['host']}/careersection/{c['section']}/jobsearch.ftl?lang=en&keyword={quote(q)}",r"jobdetail\.ftl\?job=([\w-]+)",True)
def clinch(c):
    """PageUp career sites (jobs/search). Read page by page because their keyword box is applied by the browser."""
    out={}
    for q in c.get("queries",["transportation","mobility","traffic"]):
        for n in (1,2,3):
            h,f=page(f"{c['base']}/jobs/search?page={n}&query={quote(q)}",True); new={k:v for k,v in links(h,f,r"/jobs/(?!search|saved)([\w-]{12,})/?$").items() if k not in out}
            if not new: break
            out.update(new)
    if not out: raise RuntimeError("Careers page opened, but its list of openings could not be recognised")
    return list(out.values())
def paycor(c): h,f=page(f"https://recruitingbypaycor.com/career/CareerHome.action?clientId={c['client']}",True); return list(links(h,f,r"[?&]id=(\w{8,})").values())
def google(c): return by_keyword(dict(queries=c.get("queries",["transportation","mobility data scientist","travel demand","maps traffic research"])),lambda q:f"https://www.google.com/about/careers/applications/jobs/results?q={quote(q)}&location=United%20States",r"jobs/results/(\d+)-",True)
def dayforce(c): h,f=page(f"https://jobs.dayforcehcm.com/{c['path']}",True); return list(links(h,f,r"/jobs/(\d+)").values())
def jobish(b): return sum(bool(re.search(w,b,re.I)) for w in(r"qualif|requirements",r"\bapply\b|application",r"salary|compensation|benefits|\$\d",r"responsibilit|duties|you will",r"full.time|part.time|position"))>=4
NONE_OPEN=re.compile(r"(openings|positions):?\s*(none|false)\b|(do|does) not (currently )?have any|none (currently|at this time)|\bno (\w+[ -]){0,4}(openings?|positions?|vacanc\w+|opportunities|postings?|jobs)\b|not (currently |actively |presently )*(hiring|accepting (job )?applications|recruiting)|(0|zero) (jobs|openings|results|positions)|check back (later|soon|for|again)|fully staffed|no results (were )?found|nothing (is )?(currently )?(available|open)|don.?t have any (open|current|job)",re.I)
JOBWORD2=re.compile(JOBWORD.pattern+r"|supervisor|operator|technician|mechanic|intern\b|internship|assistant|clerk|driver|worker|representative|accountant|attorney|inspector|chief|designer|developer|nurse|custodian|foreman|trainee|superintendent|planning|laborer|coordinator|president|controller|auditor|buyer|architect|programmer|agent|dispatcher|electrician|welder|cleaner",re.I)
NAV=re.compile(r"board of|directory|research (center|reports|library|areas)|director.s (update|corner|report|message)|privacy|our (team|leadership|research|people)|administrator.s|login|sign in|committee|scholarship|meet (the|our)|staff list|about |contact|executive leadership",re.I)
DULL=re.compile(r"^(apply( now| here| online)?|(view|see|read|full|download|printable|open)?\W*(the |full |complete )?(job|position)?\W*(description|details?|posting|announcement|more|pdf|job|printable)?|learn more|view)$",re.I)
def body(h):
    b=BeautifulSoup(h,"html.parser"); [x.decompose() for x in b.find_all(["nav","header","footer","script","style","noscript"])]; return text(str(b.find("main") or b))
def generic(c):
    """A careers page with no recognised hiring system. It only counts as read when it shows real postings or says there are none."""
    js=c.get("js",False); h,f=page(c["url"],js); out={}; PLACE={}; proof=False; own=urlparse(f).path.rstrip("/"); cand={}; listpage=bool(re.search(r"job|career|employ|opening|position|opportunit|vacanc|recruit|requisition",f,re.I)) or bool(BOARD.search(f))
    pages=[(h,f)]; seen={f.split("#")[0]}
    for _ in range(5):
        nx=next((v for a in BeautifulSoup(pages[-1][0],"html.parser").find_all("a",href=True) for v in[urljoin(pages[-1][1],a["href"]).split("#")[0]] if v not in seen and urlparse(v).netloc==urlparse(f).netloc and (re.fullmatch(r"(next|next page|older|›|»|>|→)\W*",a.get_text(" ",strip=True).lower()) or "next" in (a.get("rel") or []) or re.search(r"\bnext\b",(a.get("aria-label") or "").lower())) and v.startswith("http")),None)
        if not nx: break
        seen.add(nx)
        try: pages.append(page(nx,js))
        except Exception: break
    for a,f in [(a,g) for k,g in pages for a in BeautifulSoup(k,"html.parser").find_all("a",href=True)]:
        t,place=label(a); u=urljoin(f,a["href"]).split("#")[0]; PLACE.setdefault(u,place); pdf=bool(re.search(r"\.(pdf|docx?)(\?|$)",u,re.I))
        if DULL.match(t):
            t=""
            for p in list(a.parents)[:5]:
                g=p.find(["h2","h3","h4","h5","h6","strong","b"]) if p.name not in("body","html","main") else None
                if g and JOBWORD2.search(g.get_text()): t=re.sub(r"\s+"," ",g.get_text(" ",strip=True)); break
            if not t and not pdf and re.search(r"/\d*-?[a-z]+(-[a-z0-9]+)+/?$",u): t=re.sub(r"^\d+-","",u.rstrip("/").rsplit("/",1)[-1]).replace("-"," ").title()
            if not t and pdf: t=re.sub(r"[_+%20-]+"," ",re.sub(r"\.(pdf|docx?).*","",u.rsplit("/",1)[-1],flags=re.I)); t=re.sub(r"\s*(final|updated|posting|job|description|jd|\d{4,}|(january|february|march|april|may|june|july|august|september|october|november|december)\s*\d*)\b"," ",t,flags=re.I).strip()
        if not(5<len(t)<140) or not u.startswith("http") or (urlparse(u).path.rstrip("/")==own and "?" not in u) or not JOBWORD2.search(t) or NAV.search(t) or re.search(r"linkedin|facebook|twitter|mailto|instagram|youtube",u): continue
        cand.setdefault(u,t)
    rel=[(t,u) for u,t in cand.items() if C.is_relevant(t,"",c.get("track"))]
    shapes={}; [shapes.setdefault("under the list page" if own.count("/")>=1 and own not in("","/") and urlparse(u).path.startswith(own+"/") else urlparse(u).netloc+"/#job" if re.search(r"[0-9a-fA-F-]{30,}",u) else re.sub(r"\d{2,}","#",u).split("?")[0] if re.search(r"\d{2,}",urlparse(u).path) else re.sub(r"=[^&]*","=#",u) if "?" in u else u.rsplit("/",1)[0],[]).append(t) for u,t in cand.items()]
    if listpage and max([len(set(v)) for v in shapes.values()] or [0])>=3: proof=True          # three or more titles with the same kind of address: a list of openings
    tries=0
    for t,u in rel[:20]+[(t,u) for u,t in cand.items() if (t,u) not in rel][:0 if rel or proof else 5]:
        try:
            if re.search(r"\.(pdf|docx?)(\?|$)",u,re.I): ok=allowed(u) and requests.head(u,headers=UA,timeout=20,allow_redirects=True).ok; b=""
            else:
                b=text(page(u)[0]); ok=jobish(b)
                if not ok and js and tries<5: tries+=1; b=text(page(u,True)[0]); ok=jobish(b)
            if not ok: continue
            proof=True; out[u]=dict(official_job_id=re.sub(r"\W+","-",urlparse(u).path+urlparse(u).query).strip("-")[-90:] or "page",title=t,url=u,location=PLACE.get(u),description=b[:3000],**({"_text":b} if b else {}),**pay(b))
        except Exception: continue
    f=pages[0][1]; b=body(h)
    if not proof and listpage and js and len(b)<45: proof=True          # an employment page with nothing on it
    if not proof and listpage and len(b)>400 and (jobish(b) or BOARD.search(f)):      # postings written out on the page itself
        for g in BeautifulSoup(h,"html.parser").find_all(["h2","h3","h4","h5","strong","summary","button","a"]):
            t=re.sub(r"\s+"," ",g.get_text(" ",strip=True)).strip(" :–-")
            if not(8<len(t)<90) or not JOBWORD2.search(t) or NAV.search(t) or CAREER.search(t) or re.search(r"[.?!]|qualif|responsib|benefit|equal|apply|human resources|requirements|process|summary|duties|we |join|staff|internship program",t,re.I): continue
            k=re.sub(r"\W+","-",t.lower()).strip("-"); at=b.find(t); d=b[at:at+3000] if at>=0 else ""; out[f+"#"+k]=dict(official_job_id=k[:90],title=t,url=f,location=None,description=d,**({"_text":d} if len(d)>400 else {}),**pay(d))
        proof=len(out)>=(1 if jobish(b) else 3)
    if not proof and not NONE_OPEN.search(b):
        if js: print("DEBUG",f,"||",b[:350],"||"," ; ".join(f"{t}>{u[-60:]}" for u,t in list(cand.items())[:6]),flush=True)
        raise RuntimeError("Careers page opened, but its list of openings could not be recognised")
    for u,t in cand.items(): 
        if u not in out and (t,u) not in rel: out[u]=dict(official_job_id=re.sub(r"\W+","-",urlparse(u).path+urlparse(u).query).strip("-")[-90:] or "page",title=t,url=u,location=None)
    return list(out.values())
def detail(r,c):
    """Full text of one posting."""
    if c["ats"]=="workday": u=r["url"].split(f"/{c['site']}/",1)[1]; return text(get(f"https://{c['host']}/wday/cxs/{c['tenant']}/{c['site']}/{u}").json()["jobPostingInfo"]["jobDescription"])
    b=text(page(r["url"],c["ats"] in("phenom","eightfold","dayforce","clearcompany","oracle","avature"))[0]); return b if jobish(b) else ""
def amazon(c):
    out={}
    for q in ["transportation planning","transportation science","network planning transportation"]:
        for j in get("https://www.amazon.jobs/en/search.json",params=dict(base_query=q,country="USA",result_limit=100)).json()["jobs"]: out[j["id_icims"]]=dict(official_job_id=j["id_icims"],title=j["title"],url="https://www.amazon.jobs"+j["job_path"],location=(j.get("normalized_location") or "").replace(", USA",""),description=text(j.get("description")))
    return list(out.values())
def multi(c):
    """An employer that posts in more than one hiring system: every list is read, and one that does not answer fails the employer."""
    return [j for x in c["parts"] for j in ADAPTERS[x["ats"]]({"queries":c["queries"],**x} if "queries" in c else x)]
ADAPTERS.update(multi=multi,amazon=amazon,csod=csod,taleo=taleo,clinch=clinch,paycor=paycor,google=google,dejobs=dejobs,adp=adp,ultipro=ultipro,paylocity=paylocity,workable=workable,recruitee=recruitee,breezy=breezy,jazzhr=jazzhr,peopleadmin=peopleadmin,phenom=phenom,avature=avature,eightfold=eightfold,dayforce=dayforce,clearcompany=clearcompany,successfactors=successfactors,icims=icims,jobvite=jobvite,ashby=ashby,bamboohr=bamboohr,oracle=oracle,usajobs_web=usajobs_web,generic=generic)

SIGNS=[(r"https?://([\w-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:wday/cxs/[\w-]+/)?(?:[a-z]{2}-[A-Z]{2}/)?([\w-]+)",lambda m:dict(ats="workday",host=f"{m[1]}.{m[2]}.myworkdayjobs.com",tenant=m[1],site=m[3],queries=KEYWORDS)),
 (r"(?:governmentjobs|schooljobs)\.com/careers/([\w-]+)",lambda m:None if m[1]=="home" else dict(ats="neogov",agency=m[1])),
 (r"(?:boards|job-boards)\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([\w-]+)",lambda m:None if m[1]=="embed" else dict(ats="greenhouse",board=m[1])),(r"boards-api\.greenhouse\.io/v1/boards/([\w-]+)",lambda m:dict(ats="greenhouse",board=m[1])),
 (r"jobs\.lever\.co/([\w.-]+)",lambda m:dict(ats="lever",board=m[1])),(r"jobs\.ashbyhq\.com/([\w.%-]+)",lambda m:dict(ats="ashby",board=m[1])),(r"(?:careers|jobs)\.smartrecruiters\.com/([\w-]+)",lambda m:dict(ats="smartrecruiters",board=m[1])),
 (r"jobs\.jobvite\.com/(?:careers/)?([\w-]+)",lambda m:dict(ats="jobvite",board=m[1])),(r"https?://([\w-]+\.icims\.com)",lambda m:None if m[1].startswith(("www","cdn","media")) else dict(ats="icims",base="https://"+m[1])),
 (r"https?://(?:apply\.clearcompany\.com/|)([\w-]+)(?:\.clearcompany\.com|\.hrmdirect\.com|\?noheader)",lambda m:None if m[1] in("www","apply") else dict(ats="clearcompany",board=m[1])),
 (r"https?://([\w-]+)\.bamboohr\.com",lambda m:None if m[1] in("www","resources") else dict(ats="bamboohr",board=m[1])),
 (r"https?://([\w.-]+\.oraclecloud\.com)/hcmUI/CandidateExperience/\w+/sites/([\w-]+)",lambda m:dict(ats="oracle",host=m[1],site=m[2])),
 (r"https?://(recruiting\d*\.ultipro\.com|[\w-]+\.rec\.pro\.ukg\.net)/([\w-]+)/JobBoard/([\w-]{36})",lambda m:dict(ats="ultipro",host=m[1],tenant=m[2],board=m[3])),
 (r"recruiting\.paylocity\.com/recruiting/jobs/(?:All|List)/([\w-]{36})",lambda m:dict(ats="paylocity",board=m[1])),
 (r"apply\.workable\.com/(?!api/|j/)([\w-]+)",lambda m:dict(ats="workable",board=m[1])),(r"https?://([\w-]+)\.workable\.com",lambda m:None if m[1] in("www","apply","jobs","help","resources") else dict(ats="workable",board=m[1])),
 (r"https?://([\w-]+)\.recruitee\.com",lambda m:None if m[1] in("www","api","docs") else dict(ats="recruitee",board=m[1])),(r"https?://([\w-]+)\.breezy\.hr",lambda m:None if m[1] in("www","app","assets-cdn") else dict(ats="breezy",board=m[1])),
 (r"https?://([\w-]+)\.applytojob\.com",lambda m:None if m[1]=="www" else dict(ats="jazzhr",board=m[1])),
 (r"(https?://[\w-]+\.peopleadmin\.com)",lambda m:None if "//www." in m[1] else dict(ats="peopleadmin",base=m[1].replace("http:","https:"))),
 (r"workforcenow\.adp\.com/[^\"' ]*?[?&]cid=([\w-]+)(?:[^\"' ]*?ccId=(\w+))?",lambda m:dict(ats="adp",cid=m[1],cc=m[2] or "19000101_000001")),
 (r"(https?://(?!www\.)[\w-]+\.jobs)(?=[/\"'?# ]|$)",lambda m:None if "amazon.jobs" in m[1] else dict(ats="dejobs",base=m[1])),
 (r"https?://([\w-]+\.csod\.com)/ux/ats/careersite/(\d+)/home\?c=([\w-]+)",lambda m:dict(ats="csod",host=m[1],site=m[2],c=m[3])),
 (r"https?://([\w-]+\.taleo\.net)/careersection/([\w-]+)/",lambda m:None if m[2] in("theme","iam") else dict(ats="taleo",host=m[1],section=m[2])),
 (r"recruitingbypaycor\.com/career/\w+\.action\?[^\"' ]*?clientId=(\w+)",lambda m:dict(ats="paycor",client=m[1])),
 (r"jobs\.dayforcehcm\.com/((?:[a-z]{2}-[A-Z]{2}/)?[\w-]+/[\w-]+)",lambda m:dict(ats="dayforce",path=m[1])),
 (r"(https?://[\w-]+\.avature\.net/(?:[a-z]{2}_[A-Z]{2}/)?[\w-]+)",lambda m:dict(ats="avature",base=m[1])),
 (r"https?://([\w-]+)\.eightfold\.ai/careers\?[^\"' ]*domain=([\w.-]+)",lambda m:dict(ats="eightfold",host=m[1]+".eightfold.ai",domain=m[2]))]
# hiring systems without their own reader: the board address itself is read as a page
BOARD=re.compile(r"hibob|inhire\.app|taleo\.net|paycomonline|workforcenow\.adp|recruiting\.adp|myjobs\.adp|csod\.com|pageuppeople|interfolio|rippling\.com|teamtailor|applicantpro|isolvedhire|applicantstack|hirebridge|selectminds|silkroad|gupy\.io|kula\.ai|myjobs\.adp|oplign|brassring|kronos|saashr|applitrack|eightfold|jobapscloud|calcareers|calopps|hrsmart|prismhr|trakstar|recruiterbox|hiringthing|gusto\.com/boards|zohorecruit|jobaps",re.I)
TAKEN={}
def mine(c,me): k=json.dumps({a:b for a,b in c.items() if a in("ats","host","base","board","tenant")},sort_keys=True); return TAKEN.get(k,me)==me
def detect(h,url="",me=None):
    s=H.unescape(url+" "+h).replace("\\/","/")
    for p,f in SIGNS:
        for m in re.finditer(p,s):
            c=f(m)
            if c and (me is None or mine(c,me)): return c
    if url and re.search(r"cdn\.phenompeople|phenom-?people",s): p=re.match(r"(https?://[^/]+(?:/[a-z]{2,6}/[a-z]{2})?)",url)[1]; return dict(ats="phenom",base=p)
    if url and re.search(r"/jobs/search/?$",urlparse(url).path) and re.search(r"career-pages\.com|clinch|pageuppeople",s): p=urlparse(url); return dict(ats="clinch",base=f"{p.scheme}://{p.netloc}")
    if re.search(r"rmkcdn\.successfactors|jobs2web",s) and url: p=urlparse(url); return dict(ats="successfactors",base=f"{p.scheme}://{p.netloc}")
CAREER=re.compile(r"(search|see|view|browse|explore|find)( (all|our|current|open|available))* (jobs|openings|positions|opportunities)|open roles|career|employment|job (opening|opportunit|board|posting)|^jobs?$|join (us|our team)|work (with|for|at) |vacanc|opportunities|human resources|current openings|open positions",re.I)
STOP=set("the of and for area metropolitan planning organization regional council government governments commission transportation association department state city county mpo cog study national company group us services center institute university".split())
def named(e,h):
    """Guards against a wrong or expired web address: the page must mention a distinctive word of the name."""
    w=[x for x in re.findall(r"[a-z]{3,}|[A-Z]{2,}",e["employer_name"].replace("&"," ")) if 1]; w={x.lower() for x in re.findall(r"[A-Za-z]{3,}",e["employer_name"])}-STOP; t=text(h).lower(); ini="".join(x[0] for x in re.findall(r"[A-Z][a-z]+",e["employer_name"])).lower(); dom=re.sub(r"^www\.","",urlparse(e.get("official_website") or "").netloc).split(".")[0].lower()
    return not w or any(x in t for x in w) or any(len(x)>3 and re.search(rf"\b{re.escape(x)}\b",t) for x in(ini,dom))
SLUG=("neogov","greenhouse","lever","jobvite","jazzhr","dejobs","clearcompany","breezy","bamboohr","workable","ashby","recruitee","smartrecruiters")
def owns(e,c):
    """A site can link to a contractor's or partner's job board. A board with a readable name has to carry the employer's name, or name the employer on its page."""
    if c["ats"] not in SLUG: return True
    k=re.sub(r"\W","",str(c.get("board") or c.get("agency") or c.get("base") or "").lower()); name=re.sub(r"\s*\(.*?\)","",e["employer_name"]).strip()
    w={x.lower() for x in re.findall(r"[A-Za-z]{3,}",name)}-STOP-{x.lower() for n in R.STATES for x in n.split()}; ini="".join(x[0] for x in re.findall(r"[A-Z][A-Za-z]*",name)).lower(); dom=[x for x in re.sub(r"^www\.","",urlparse(e.get("official_website") or "").netloc).split(".")[:-1] if len(x)>2 and x not in("com","gov","state","www")]
    st=e.get("state") or ""; full=next((n for n,a in R.STATES.items() if a==st),"").replace(" ","").lower()
    if e.get("employer_type") in("State Government","Transit Agency") and full and (k.startswith(full) or k in(st.lower(),"stateof"+full,st.lower()+"gov")): return True      # one board for the whole state government
    if any(x in k for x in w) or (len(ini)>2 and ini in k) or any(x in k for x in dom): return True
    try: return name.lower() in text(page({"neogov":"https://www.governmentjobs.com/careers/{}","greenhouse":"https://job-boards.greenhouse.io/{}","lever":"https://jobs.lever.co/{}","jobvite":"https://jobs.jobvite.com/{}/jobs","jazzhr":"https://{}.applytojob.com/apply"}[c["ats"]].format(c.get("board") or c.get("agency")))[0]).lower()
    except Exception: return False
def sitemap(f):
    """Careers pages listed in the site's own map."""
    o=urlparse(f); root=f"{o.scheme}://{o.netloc}"; todo=[root+"/sitemap.xml"]; hit=[]; n=0
    while todo and n<5:
        u=todo.pop(0); n+=1
        if not allowed(u): continue
        try: x=get(u).text
        except Exception: continue
        L=re.findall(r"<loc>\s*([^<\s]+)",x); todo+=[l for l in L if l.endswith(".xml") and re.search("page|sitemap",l)][:4]
        hit+=[l for l in L if re.search(r"/(careers?|jobs?|employment|join-?(us|our-team)|work-(with|for)-us|(job|career|employment)-(openings?|opportunit\w+)|open-positions|vacancies)[^/]*/?$",l,re.I)]
    return sorted(set(hit),key=len)[:4]
def discover(e,use_js=True,starts=()):
    seen=set(); q=[(u,1) for u in starts]; first=None; err=None
    if e.get("careers_url") and "governmentjobs.com" not in urlparse(e["careers_url"]).netloc: q.append((e["careers_url"],2))
    elif e.get("careers_url"):
        c=detect("",e["careers_url"]);
        if c: return c,e["careers_url"]
    if e.get("official_website"): q.append((e["official_website"],0))
    if not q: raise RuntimeError("No official website recorded")
    pages=[]; js_tries=0
    while q and len(seen)<14:
        u,d=q.pop(0); k=u.split("#")[0].rstrip("/")
        if k in seen: continue
        seen.add(k); c=detect("",u,e.get("employer_id"))
        if c: return c,u
        try: h,f=page(u)
        except Exception as x:
            err=err or x
            if d==0 and use_js and js_tries<1 and "robots" not in str(x) and "HTTPError" not in type(x).__name__:
                js_tries+=1
                try: h,f=page(u,True)
                except Exception: continue
            else: continue
        if d==0 and not named(e,h) and use_js:
            try: h,f=page(u,True)
            except Exception: pass
        if d==0 and not named(e,h): err=RuntimeError("The recorded website does not mention this organization"); continue
        c=detect(h if d else "",f,e.get("employer_id"))
        if c: return c,f
        if d: pages.append(f)
        nxt=[]
        for a in BeautifulSoup(h,"html.parser").find_all("a",href=True):
            t=a.get_text(" ",strip=True); v=urljoin(f,a["href"])
            if v.startswith("http") and ((CAREER.search(t) or re.search(r"career|employment|/jobs?(/|$)|job-opp|vacanc",v,re.I)) or BOARD.search(v)) and not re.search(r"jobdetail|viewRequisition|/jobs/\d+\?|[?&]jobId=\d|linkedin|facebook|indeed|twitter|\.pdf$|/news/|/blog/",v): nxt.append((-1 if BOARD.search(v) or re.search(r"(search|see|view|browse|explore|find|current|open|available)( (all|our|current|open|available))* (jobs|openings|positions|opportunities|roles)",t,re.I) else 0 if re.search("career|job|employ",t,re.I) else 1,v))
        for _,v in sorted(set(nxt))[:8]: q.append((v,d+1))
        if d==0 and not nxt:
            try: q+=[(x,1) for x in sitemap(f)]
            except Exception: pass
        if d==0 and not nxt: q+=[(urljoin(f,p),1) for p in("/careers","/jobs","/employment","/about/careers")]
    rank=lambda u:(not BOARD.search(u),not re.search(r"opening|opportunit|current|vacanc|positions|search|jobs",u,re.I),not re.search("career|employ|job",u,re.I)); last=None
    for u in sorted(dict.fromkeys(pages),key=rank)[:5]:
        for js in ((False,True) if use_js else (False,)):
            try:
                if js:
                    h,f=page(u,True); c=detect(h,f,e.get("employer_id"))
                    if c: return c,u
                g=dict(ats="generic",url=u,**({"js":True} if js else {})); generic(g); return g,u
            except Exception as x: last=x
    if last: raise last
    if len(seen)>1 and "404" in str(err): err=RuntimeError("No page with job openings found on the official website")
    raise err if err else RuntimeError("No careers page found from the official website")
