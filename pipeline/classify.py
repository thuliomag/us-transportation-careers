"""Pure functions: category, salary normalisation, status, and the 0-100 match score. No network, no database."""
from __future__ import annotations
import datetime as dt, re
P,D,R = "Transportation Planning & Policy","Data Science, Modeling & Analytics","Research, Engineering & Emerging Technologies"
SPEC2CAT = {**dict.fromkeys(["Transportation Planning","Transportation Policy","Transportation Economics","Urban Planning","Regional Planning","Transit Planning","Freight","Micromobility"],P),
 **dict.fromkeys(["Travel Demand Modeling","Activity-Based Modeling","Transportation Data Science","Travel Behavior","Survey Design / Collection","GIS","AI / Machine Learning"],D),
 **dict.fromkeys(["Transportation Research","Autonomous Vehicles","Connected Vehicles","Transportation Simulation","Traffic Engineering","Transit Operations","Transportation Electrification","Emerging Technologies"],R)}
# (pattern on title, specialization): used for newly crawled jobs
TITLE_RULES = [(r"travel (demand )?model|demand model|forecast|modeler","Travel Demand Modeling"),(r"activity.based","Activity-Based Modeling"),(r"data scien|analytics","Transportation Data Science"),
 (r"transit|bus rapid|rail plan|service plan","Transit Planning"),(r"schedul","Transit Operations"),(r"regional plan","Regional Planning"),(r"urban|city plan|land use","Urban Planning"),(r"freight|goods movement","Freight"),
 (r"econom","Transportation Economics"),(r"policy","Transportation Policy"),(r"autonomous|automated vehicle|\bAV\b","Autonomous Vehicles"),(r"connected vehicle|intelligent transportation|\bITS\b","Connected Vehicles"),
 (r"simulation|digital twin|micro.?sim","Transportation Simulation"),(r"traffic|transportation engineer","Traffic Engineering"),(r"\bGIS\b|geospatial","GIS"),(r"machine learning|\bAI\b","AI / Machine Learning"),
 (r"postdoc|research","Transportation Research"),(r"electrif|\bEV\b|charging","Transportation Electrification"),(r"bicycle|pedestrian|active transp|micromobil","Micromobility"),(r"survey","Survey Design / Collection"),
 (r"transportation (planner|planning)|mobility plan|transportation analyst","Transportation Planning")]
RELEVANT = re.compile(r"transport(?!er)|\btransit\b|mobility|traffic|travel (demand|model|behavior|forecast)|freight|regional plann|corridor|active transp|micromobil|multimodal|vision zero|long.range plan",re.I)
FAMILY = re.compile(r"data scien|research scien|researcher|postdoc|model(l)?er|econom|policy|planner|operations research|simulation|applied scien|statistic|geospatial|behavior(al)? scien",re.I)
CONTEXT = re.compile(r"transportation (plan|system|data|model|research|polic|engineer)|travel (demand|behavior|time|survey|model)|traffic (model|flow|safety|simul|data)|urban mobility|mobility (data|service|research|system)|ride.?(hail|shar)|public transit|transit (agenc|plan)|marketplace|econometric",re.I)
EXCLUDE = re.compile(r"\bintern(s|ship)?\b|\bco-?op\b|driver\b|operator|mechanic|custodian|dispatch|electrician|laborer|technician|\bclerk|travel (nurse|baseball|agent)|orientation and mobility|entry.level|early career|structur|bridge|geotech|fabrication|inspect|construction|lifeguard|school bus|crossing guard|assistant transportation planner|transportation (security|assistant|aide|officer)|patient|\bnurse|physical therap|early mobility|(global|internal|talent|economic|upward) mobility|(site|web|network|air|foot) traffic|air traffic|traffic (signal|control|enforcement|court|officer|maintenance|sign)|freight (broker|handler|sales)|\bsales\b|account (executive|manager)|recruit|warehouse|attorney|counsel|accountant|payroll|roadway design|highway design|\bCADD?\b|surveyor|software engineer|security engineer|firmware|hardware|administrative (assistant|specialist)|trainee|student|supervisor.{0,20}(shift|yard)|cleaner|storekeeper|police|parking|mobile device|mobility (ware|solutions? sales)",re.I)
MULT = {"annual":1,"monthly":12,"biweekly":26,"weekly":52,"hourly":2080}

def is_relevant(title, text=""):
    """A clear transportation title, or a research/data/policy title whose text is genuinely about transportation."""
    return bool(not EXCLUDE.search(title) and (RELEVANT.search(title) or (FAMILY.search(title) and len({m.lower() if isinstance(m,str) else m[0].lower() for m in (x.group(0) for x in CONTEXT.finditer(text or ""))})>=2)))
def specialize(title):
    out=[s for p,s in TITLE_RULES if re.search(p,title,re.I)]
    return list(dict.fromkeys(out)) or ["Transportation Planning"]
def categories(specs):
    c=[SPEC2CAT.get(s,P) for s in specs]; return c[0], [x for x in dict.fromkeys(c) if x!=c[0]]
def seniority(title):
    for p,s in [(r"senior research scientist","Senior Research Scientist"),(r"research scientist|postdoc|post doctoral","Research Scientist"),(r"director","Director"),(r"principal","Principal"),(r"\blead\b","Lead"),(r"manager|supervisor","Manager"),
                (r"senior|\bsr\b|\bIII\b|\bIV\b","Senior"),(r"assistant|associate|\bI\b","Associate")]:
        if re.search(p,title,re.I if p!=r"assistant|associate|\bI\b" else 0): return s
    return "Mid-Level"
def annual(v,unit): return None if v is None or unit not in MULT else round(v*MULT[unit])
def close_estimate(text, seen):
    """'2 weeks' -> an approximate date. The portal rounds down, so this is the earliest likely close."""
    m=re.match(r"(\d+)\s+(day|week|month)",text or "");
    return None if not m else (seen+dt.timedelta(days=int(m[1])*{"day":1,"week":7,"month":30}[m[2]])).isoformat()
def status(job, today):
    if job.get("verification_override"): return job["verification_override"]
    exact,est=job.get("application_deadline"),job.get("close_estimate")
    if exact and exact<today.isoformat(): return "Closed / Expired"
    if not exact and est and est<today.isoformat(): return "Status Unconfirmed"
    near=exact or est
    return "Closing Soon" if near and near<=(today+dt.timedelta(days=7)).isoformat() else "Verified Open"

W = dict(planning=30,data=25,research=20,education=15,seniority=10)
def match(job):
    """Rule-based and fully explainable. Listing-only jobs are scored on title and specialization alone and flagged as such."""
    t=" ".join([job["official_job_title"],job.get("description") or "",*job.get("responsibilities",[]),*job.get("qualifications",[]),*job.get("preferred",[]),*job.get("skills",[]),job.get("department") or ""]).lower()
    s=set(job["specializations"]); has=lambda *k: any(x in t for x in k); full=job.get("evidence")=="full"; why=[]
    pl=0.15
    if s&{"Transportation Planning","Regional Planning","Transit Planning"}: pl=.7; why.append("Transportation planning is the core of the role")
    elif s&{"Urban Planning","Freight","Transportation Policy","Transportation Economics"}: pl=.5; why.append("Planning or policy work close to your field")
    elif s&{"Traffic Engineering","Transportation Research","Transportation Simulation","Autonomous Vehicles","Connected Vehicles"}: pl=.4
    if s&{"Travel Demand Modeling","Activity-Based Modeling"}: 
        core=job["specializations"][0] in ("Travel Demand Modeling","Activity-Based Modeling")
        pl=1 if core else .85; why.insert(0,"Direct travel demand modeling role" if core else "Includes travel demand modeling work")
    elif has("travel demand","traffic assignment","traveler behavior","travel behavior"): pl=min(1,pl+.25); why.append("Mentions travel demand or traveler behavior")
    da=.2
    if s&{"Travel Demand Modeling","Transportation Data Science","Activity-Based Modeling","AI / Machine Learning"}: da=.75; why.append("Modeling and data science are central")
    elif s&{"Transportation Simulation","GIS","Travel Behavior","Survey Design / Collection"}: da=.55; why.append("Quantitative or simulation work")
    elif has("data analysis","analyst","economic analysis"): da=.45
    if has("python"," r ","statistic","econometric"): da=min(1,da+.25); why.append("Asks for statistics, Python or R")
    re_=.2
    if s&{"Transportation Research"}: re_=1; why.append("Transportation research position")
    elif s&{"Travel Demand Modeling","Travel Behavior","Autonomous Vehicles","Transportation Simulation","Connected Vehicles"}: re_=.7
    elif s&{"Transportation Data Science","Transportation Policy","Freight"}: re_=.45
    ed_=set(job.get("education") or [])
    if "PhD Required" in ed_: ed=1; why.append("PhD required")
    elif "PhD Preferred" in ed_ or "phd" in t: ed=.95; why.append("PhD preferred")
    elif "Master's" in ed_: ed=.8; why.append("Graduate degree required")
    elif ed_: ed=.6
    else: ed=.5
    if has("civil engineering"): ed=min(1,ed+.1); why.append("Names civil engineering as a qualifying degree")
    se={"Principal":1,"Senior":1,"Research Scientist":.9,"Senior Research Scientist":1,"Lead":1,"Mid-Level":.85,"Manager":.7,"Director":.5,"Associate":.45,"Entry Level":.1}.get(job.get("seniority"),.6)
    parts=dict(planning=pl,data=da,research=re_,education=ed,seniority=se)
    score=round(sum(W[k]*v for k,v in parts.items()))
    miss=[]
    x=job.get("experience") or ""
    if "10+" in x: miss.append("Asks for 10+ years; check against your record")
    if "within the last three" in x or "No more than three" in x or "no more than five" in x: miss.append("Limits how recent the PhD must be: "+x[0].lower()+x[1:])
    if "PE II" in job["official_job_title"] or (s=={"Traffic Engineering"} and re.search("senior|engineer",job["official_job_title"],re.I)): miss.append("May need a PE license; not confirmed from the listing" if not full else "Check PE license requirement")
    if job.get("eligibility_note"): miss.append(job["eligibility_note"])
    return dict(score=score,parts={k:round(W[k]*v,1) for k,v in parts.items()},reasons=why[:5],gaps=miss,basis="Full posting" if full else "Title and listing only")
