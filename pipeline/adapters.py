"""One small function per hiring system. Each returns a list of dicts:
   official_job_id, title, url, and (only if the source states them) location, description, date_posted, closes_text, pay_min/max/unit, employment_type.
Any error is raised: the caller records the employer as "Search unsuccessful", never as zero vacancies."""
import html, os, re, threading, time, requests
from bs4 import BeautifulSoup
UA={"User-Agent":"transport-careers/1.0 (personal job search; contact: set CONTACT_EMAIL)".replace("set CONTACT_EMAIL",os.getenv("CONTACT_EMAIL","not set"))}
waited=threading.local(); _down={}; _next={}; _lk=threading.Lock()
def reset(): _down.clear()
def polite(url):
    """One request at a time per hiring system, spaced out, so shared portals are not overloaded."""
    h=requests.utils.urlparse(url).netloc; g=next((x for x in("governmentjobs.com","myworkdayjobs.com","icims.com","oraclecloud.com","usajobs.gov") if h.endswith(x)),h); gap={"governmentjobs.com":4,"myworkdayjobs.com":2.5}.get(g,1)
    with _lk: t=max(time.time(),_next.get(g,0)); _next[g]=t+gap
    w=max(0,t-time.time()); time.sleep(w); waited.s=getattr(waited,"s",0)+w
def send(method,url,**k):
    """Waits and tries again when a portal asks for a pause or drops the connection; any other refusal is final."""
    g=requests.utils.urlparse(url).netloc
    if _down.get(g,0)>=3: raise RuntimeError(f"{g} stopped answering this machine; it will be tried again in the next search")
    for n in range(4):
        polite(url)
        try: r=requests.request(method,url,**k)
        except (requests.ConnectionError,requests.Timeout):
            if n>0: _down[g]=_down.get(g,0)+1; raise
            time.sleep(20); continue
        _down.pop(g,None)
        if r.status_code not in(429,503) or n==3: r.raise_for_status(); return r
        time.sleep(min(60,int(r.headers.get("Retry-After","0")) if r.headers.get("Retry-After","0").isdigit() and r.headers.get("Retry-After")!="0" else 12*(n+1)))
def get(url,**k): return send("GET",url,headers={**UA,**k.pop("headers",{})},timeout=30,**k)
def text(h): return re.sub(r"\s+"," ",BeautifulSoup(html.unescape(h or ""),"html.parser").get_text(" ")).strip()
PAY=re.compile(r"\$([\d,]+(?:\.\d+)?)(?:\s*(?:-|–|—|to)\s*\$?([\d,]+(?:\.\d+)?))?\s*(Annually|Hourly|Monthly|Biweekly|Weekly|USD)?",re.I)
def pay(t,need_unit=True):
    m=PAY.search(t or ""); 
    if not m or (need_unit and not m[3]): return {}
    f=lambda s: float(s.replace(",","")) ; lo=f(m[1]); hi=f(m[2]) if m[2] else lo; u=(m[3] or "").lower()
    unit={"annually":"annual","usd":"annual"}.get(u,u)
    return dict(pay_min=lo,pay_max=hi,pay_unit=unit)

def greenhouse(c):
    d=get(f"https://boards-api.greenhouse.io/v1/boards/{c['board']}/jobs",params={"content":"true"}).json(); return parse_greenhouse(d)
def parse_greenhouse(d):
    out=[]
    for j in d["jobs"]:
        t=text(j.get("content")); out.append(dict(official_job_id=str(j["id"]),title=j["title"].strip(),url=j["absolute_url"],location=(j.get("location") or {}).get("name"),description=t,
            date_posted=(j.get("first_published") or "")[:10] or None,application_deadline=(j.get("application_deadline") or "")[:10] or None,**pay(t)))
    return out
def lever(c):
    return [dict(official_job_id=j["id"],title=j["text"],url=j["hostedUrl"],location=(j.get("categories") or {}).get("location"),description=j.get("descriptionPlain",""),employment_type=(j.get("categories") or {}).get("commitment"))
            for j in get(f"https://api.lever.co/v0/postings/{c['board']}",params={"mode":"json"}).json()]
def smartrecruiters(c):
    out=[];o=0
    while True:
        d=get(f"https://api.smartrecruiters.com/v1/companies/{c['board']}/postings",params={"q":c.get("query","transportation"),"limit":100,"offset":o,"country":"us"}).json()
        out+=[dict(official_job_id=j["id"],title=j["name"],url=f"https://jobs.smartrecruiters.com/{c['board']}/{j['id']}",location=f"{j['location'].get('city','')}, {j['location'].get('region','')}",date_posted=j.get("releasedDate","")[:10] or None) for j in d["content"]]
        o+=100
        if o>=d["totalFound"]: return out
def workday(c):
    out={}
    for q in c.get("queries",["transportation"]):
        o=0
        while True:
            r=send("POST",f"https://{c['host']}/wday/cxs/{c['tenant']}/{c['site']}/jobs",json={"appliedFacets":{},"limit":20,"offset":o,"searchText":q},headers=UA,timeout=30); d=r.json()
            for j in d["jobPostings"]:
                i=(j.get("bulletFields") or [j["externalPath"].rsplit("_",1)[-1]])[0]
                out[i]=dict(official_job_id=i,title=j["title"],url=f"https://{c['host']}/en-US/{c['site']}{j['externalPath']}",location=j.get("locationsText"),date_posted_text=j.get("postedOn"))
            o+=20
            if o>=min(d.get("total",0) or 0,200) or not d["jobPostings"]: break
    return list(out.values())
def neogov(c):
    """Reads the whole board, or searches it by keyword when it is a statewide or citywide board with many postings."""
    out={}; first=_neo(c,1,None); m=re.search(r"([\d,]+)\s+jobs?\s+found",text(first)); total=int(m[1].replace(",","")) if m else None
    if total is None and not parse_neogov(first): raise RuntimeError("The NEOGOV board could not be read")
    for q in (["transportation","transit","traffic","mobility","planner"] if (total or 0)>150 else [None]):
        for p in range(1,16 if q is None else 5):
            new=[x for x in parse_neogov(first if (p,q)==(1,None) else _neo(c,p,q)) if x["official_job_id"] not in out]
            if not new: break
            out.update({x["official_job_id"]:x for x in new})
            if len(new)<10 or (q is None and total and len(out)>=total): break
    return list(out.values())
def _neo(c,p,q): return get("https://www.governmentjobs.com/careers/home/index",params={"agency":c["agency"],"sort":"PositionTitle","isDescendingSort":"false","page":p,**({"keyword":q} if q else {})},headers={"X-Requested-With":"XMLHttpRequest"}).text
def parse_neogov(h):
    """Keyed on the job-link pattern rather than CSS classes, so restyling does not break it."""
    s=BeautifulSoup(h,"html.parser"); out={}
    for a in s.find_all("a",href=re.compile(r"/jobs/\d+")):
        i=re.search(r"/jobs/(\d+(?:-\d)?)",a["href"])[1]; box=a.find_parent("li") or a.find_parent("div"); t=box.get_text(" | ",strip=True) if box else ""
        if i in out: continue
        m=re.search(r"Closes in (\d+ \w+)",t); lis=[x.get_text(" ",strip=True) for x in box.find_all("li")] if box else []
        out[i]=dict(official_job_id=i,title=re.sub(r"\s*(New Job)?\s*Link will be opened.*","",a.get_text(" ",strip=True)),url=requests.compat.urljoin("https://www.governmentjobs.com",a["href"]),location=lis[0] if lis else None,closes_text=m[1] if m else None,**pay(t))
    return list(out.values())
ADAPTERS=dict(greenhouse=greenhouse,lever=lever,smartrecruiters=smartrecruiters,workday=workday,neogov=neogov)
