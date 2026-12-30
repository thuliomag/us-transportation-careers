"""Diagnosis: what does an address show? Reads .github/probe.txt (one address per line) and prints a short report. Same courtesy rules as the search."""
import re, sys
from concurrent.futures import ThreadPoolExecutor
from pipeline import adapters_extra as X; from pipeline.adapters import text
def workday(u):
    """How does a Workday board answer one single request?"""
    import requests,time; h,t,site=u.split()[1:4]; out=[f"\n# WD {h}"]
    for q in("transportation","travel demand"):
        r=requests.post(f"https://{h}/wday/cxs/{t}/{site}/jobs",json={"appliedFacets":{},"limit":20,"offset":0,"searchText":q},headers={**X.UA,"Accept":"application/json"},timeout=30)
        out.append(f"{q}: {r.status_code} total={r.json().get('total') if r.ok else ''} {({k:v for k,v in r.headers.items() if k.lower() in('retry-after','server','cf-ray','x-ratelimit-remaining','x-wd-request-id')})} {'' if r.ok else r.text[:120]}"); time.sleep(8)
    return "\n".join(out)
def one(u):
    if u.startswith("WD "):
        try: return workday(u)
        except Exception as x: return f"\n# {u} {x}"
    out=[f"\n# {u}"]; X.budget(120); u,_,want=u.partition(" "); js=want.startswith("js")
    for mode in ([True] if js else [False,True]):
        try:
            h,f=X.page(u,mode); s=X.BeautifulSoup(h,"html.parser"); c=X.detect(h,f); L=[]
            for a in s.find_all("a",href=True):
                t=re.sub(r"\s+"," ",a.get_text(" ",strip=True))[:60]; v=X.urljoin(f,a["href"])
                if (X.CAREER.search(t) or X.BOARD.search(v) or re.search(r"career|employ|/jobs?\b|job-|vacanc|opening|requisition|recruit|position",v+" "+t,re.I)) and f"{t}>{v}" not in L: L.append(f"{t}>{v[:130]}")
            out.append(f"{'browser' if mode else 'plain'} -> {f[:140]} | {(s.title.get_text() if s.title else '')[:70].strip()} | board={c}\n  "+"\n  ".join(L[:22])+f"\n  TEXT {X.body(h)[:700 if 'text' in want else 260]}")
            if c or len(L)>4: break
        except Exception as x: out.append(f"{'browser' if mode else 'plain'} FAILED {type(x).__name__} {str(x)[:170]}")
    return "\n".join(out)
if __name__=="__main__":
    U=[l.strip() for l in open(".github/probe.txt") if l.strip()]
    with ThreadPoolExecutor(5) as ex:
        r=list(ex.map(one,U)); [ex.submit(X.close_browser) for _ in range(6)]
    open("probe-result.txt","w").write("\n".join(r)); print(len(r))
