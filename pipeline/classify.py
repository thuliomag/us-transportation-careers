"""Pure functions: category, salary normalisation, status, and the 0-100 match score. No network, no database."""
from __future__ import annotations
import datetime as dt, re
P,D,R = "Transportation Planning & Policy","Data Science, Modeling & Analytics","Research, Engineering & Emerging Technologies"
SPEC2CAT = {**dict.fromkeys(["Transportation Planning","Transportation Policy","Transportation Economics","Urban Planning","Regional Planning","Transit Planning","Freight","Micromobility","Air Travel & Aviation"],P),
 **dict.fromkeys(["Travel Demand Modeling","Activity-Based Modeling","Transportation Data Science","Travel Behavior","Survey Design / Collection","GIS","AI / Machine Learning","Financial Data & Economics"],D),
 **dict.fromkeys(["Transportation Research","Autonomous Vehicles","Connected Vehicles","Transportation Simulation","Traffic Engineering","Transit Operations","Transportation Electrification","Emerging Technologies"],R)}
# (pattern on title, specialization): used for newly crawled jobs
TITLE_RULES = [(r"travel (demand )?model|demand model|forecast|modeler","Travel Demand Modeling"),(r"activity.based","Activity-Based Modeling"),(r"data scien|analytics","Transportation Data Science"),
 (r"transit|bus rapid|rail plan|service plan","Transit Planning"),(r"schedul","Transit Operations"),(r"regional plan","Regional Planning"),(r"urban|city plan|land use","Urban Planning"),(r"freight|goods movement","Freight"),
 (r"econom","Transportation Economics"),(r"policy","Transportation Policy"),(r"autonomous|automated vehicle|\bAV\b","Autonomous Vehicles"),(r"connected vehicle|intelligent transportation|\bITS\b","Connected Vehicles"),
 (r"simulation|digital twin|micro.?sim","Transportation Simulation"),(r"traffic|transportation engineer","Traffic Engineering"),(r"\bGIS\b|geospatial","GIS"),(r"machine learning|\bAI\b","AI / Machine Learning"),
 (r"postdoc|research","Transportation Research"),(r"electrif|\bEV\b|charging","Transportation Electrification"),(r"bicycle|pedestrian|active transp|micromobil","Micromobility"),(r"survey|behaviou?ral (scien|research)","Survey Design / Collection"),
 (r"transportation (planner|planning)|mobility plan|transportation analyst","Transportation Planning")]
RELEVANT = re.compile(r"transport(?!er)|\btransit\b|mobility|traffic(?!k)|travel (demand|model|behavior|forecast)|freight|regional plann|corridor|active transp|micromobil|multimodal|vision zero|long.range plan",re.I)
FAMILY = re.compile(r"data scien|research scien|researcher|postdoc|model(l)?er|econom|policy|planner|operations research|simulation|applied scien|statistic|geospatial|behavior(al)? scien",re.I)
CONTEXT = re.compile(r"transportation (plan|system|data|model|research|polic|engineer)|travel (demand|behavior|time|survey|model)|traffic (model|flow|safety|simul|data)|urban mobility|mobility (data|service|research|system)|ride.?(hail|shar)|public transit|transit (agenc|plan)|marketplace|econometric",re.I)
EXCLUDE = re.compile(r"\broadway(?! (safety|network|data|plan))|\bCEI\b|\bEIT\b|engineer.in.training|\btax\b|\bSAP\b|(ocean|air) freight|business development|mobility core|council assistant|management center (shift )?supervisor|vertical transportation|survey specialist i|transit security|watershed|transportation design|traffic intelligence|system assurance|paratransit operat|\bintern(s|ship)?\b|\bco-?op\b|driver\b|operator|mechanic|custodian|dispatch|electrician|laborer|technician|\bclerk|travel (nurse|baseball|agent)|orientation and mobility|entry.level|early career|structur|bridge|geotech|fabrication|inspect|construction|lifeguard|school bus|crossing guard|assistant transportation planner|transportation (security|assistant|aide|officer)|patient|\bnurse|physical therap|early mobility|(global|internal|talent|economic|upward) mobility|(site|web|network|air|foot) traffic|air traffic|traffic (signal|control|enforcement|court|officer|maintenance|sign)|freight (broker|handler|sales)|\bsales\b|account (executive|manager)|recruit|warehouse|attorney|counsel|accountant|payroll|roadway design|highway design|\bCADD?\b|surveyor|software engineer|security engineer|firmware|hardware|administrative (assistant|specialist)|trainee|student|supervisor.{0,20}(shift|yard)|cleaner|storekeeper|police|parking|mobile device|mobility (ware|solutions? sales)|^transmodeler|immigration|guest services|court services|transportation worker|reclamation|transit helper|\bhelper\b|ferry|\bMX\b|surveying|composites|maintenance of traffic|\bMOT\b|drainage|hydraul|stormwater|resident engineer|architect(ure)?\b|airway transportation|superintendent|\brepair|splicer|line worker|pattern maker|supervisor i\b|customer service|scholarship|(master.?s|degree|pathway) program|data collector|information editor|orientation & mobility|cation transport|(electron|charge|heat|neutron|particle|radiation|ion|mass|membrane|fluid) transport|transport (phenomena|in )|design (engineer|manager|lead|project)|engineers? and designers|designers?\b|highway/roadway|roadway/highway|electrical engineer|signals discipline|airfield|scheduler|facilities|social innovation|transportation safety & security|rail engineering|product designer|economic mobility|physical transport",re.I)
STRIP=re.compile(r"(SF|San Francisco)?\s*Municipal Transportation( Agency)?|\(?NY ?HELPS\)?",re.I)
MARKET=re.compile(r"\s*[-–|,]\s*transportation (market|group|division|practice|sector)\s*$",re.I)
MULT = {"annual":1,"monthly":12,"biweekly":26,"weekly":52,"hourly":2080}

# Two extra fields the candidate asked for. Each has its own idea of a relevant title.
AIR=re.compile(r"(customer|passenger|travell?er|consumer|guest|market|user|ux|cx|behaviou?r\w*) (experience |digital )?(\w+ )?(insight|research|analytic|science|intelligence|listening|behavio)|voice of (the )?customer|survey|behaviou?ral|data scien|decision scien|operations research|\bOR\b (scientist|analyst)|network (planning|strategy|analy)|schedule planning|demand (forecast|model|plan)|revenue (management|analy|scien)|pricing (scien|analy)|forecast|airport plann|aviation (plann|research|analy|econom|consult|forecast)|air(line|port|space)? (plann|econom|research|analy)|air service|research scien|econom(ist|ics)|statistic|urban air mobility|advanced air mobility|airspace|ecosystem analyst|market analy|mobility",re.I)
FIN=re.compile(r"data scien|data analy|analytics|quantitative|\bquant\b|econom(ist|ic)|statistic|research(er)? |research$|(customer|user|market|consumer|credit|business|investment|strategy|product|risk|pricing) (insight|research|analy|model)|modeling|modell?er|forecast|decision scien|machine learning|applied scien|project finance|infrastructure (finance|invest|research)|geospatial",re.I)
FRT=re.compile(r"data scien|operations research|network (plan|design|model|strateg|optimi)|forecast|econom|statistic|research|transportation (plan|model|analy|polic|data|strateg)|decision scien|public (policy|affairs) analy|simulation|optimi[sz]ation|geospatial|pricing (analy|scien)",re.I)
SURVEY=re.compile(r"survey (method|scien|stat|research|design|manager|director)|travel survey|survey (?:and|&) |behaviou?ral (scien|research|econom)",re.I)
NOT_AIR=re.compile(r"supply chain|procure|manufactur|mainten|avionics|propulsion|aerodynam|software|embedded|flight (attendant|test|ops)|pilot|weapon|missile|cyber|tooling|quality|wiring|materials|stress|demand planner|production|payload|satellite|systems? engineer|test engineer|tax|audit",re.I)
NOT_FIN=re.compile(r"software|infrastructure engineer|devops|security|\btax\b|audit|\bAML\b|\bKYC\b|compliance|teller|loan officer|help ?desk|customer support|branch",re.I)
PT=re.compile(r"(fluen|proficien|speak|bilingual|language|knowledge|command|written|verbal|native|skills?)[^.]{0,80}\bportuguese\b|\bportuguese\b[^.]{0,60}(fluen|proficien|speak|required|preferred|a plus|desirable|language|skills|advantage)",re.I)
ROLE=re.compile(r"planner|ologist\b|statistician|expert\b|engineer|analyst|manager|model(l)?er|scientist|director|specialist|coordinator|researcher|research|postdoc|economist|fellow|\blead\b|leader|administrator|consultant|professor|officer|supervisor|strategist|president|\bvp\b|developer|controller|associate|scholar",re.I)
def is_relevant(title, text="", track=None):
    """A clear transportation title, or a research/data/policy title whose text is genuinely about transportation."""
    title=STRIP.sub(" ",title); market=MARKET.search(title)      # "Civil Engineer - Transportation Market": the ending names the department, not the job
    if market: title=title[:market.start()]
    if not ROLE.search(title) or re.search(r"case study|transport officer|safety officer|call center|warranty|funding opportunit|\bfunds?$",title,re.I): return False
    if EXCLUDE.search(title) or re.search(r"\b0\s*(-|–|to)\s*[1-3]\+? years",text or ""): return False
    if track=="aviation": return bool(AIR.search(title) and not NOT_AIR.search(title) and not re.search(r"spare parts|parts (forecast|planning|inventory)|inventory forecast|supply chain organization",text or "",re.I))
    if track=="freight": return bool(FRT.search(title) and not NOT_AIR.search(title))
    if track=="general" and SURVEY.search(title): return True
    if track=="finance_pt": return bool(FIN.search(title) and not NOT_FIN.search(title))
    if track=="finance" and FIN.search(title) and not NOT_FIN.search(title) and PT.search(title+" "+(text or "")): return True
    if market and FAMILY.search(title): return True
    return bool(RELEVANT.search(title) or (FAMILY.search(title) and len({x.group(0).lower() for x in CONTEXT.finditer(text or "")})>=2))
def specialize(title, track=None):
    out=[s for p,s in TITLE_RULES if re.search(p,title,re.I)]
    if track=="aviation":
        if not re.search(r"passenger|travel|demand|network|traffic|air service",title,re.I): out=[x for x in out if x!="Travel Demand Modeling"]
        if re.search(r"insight|customer|passenger|travell?er|consumer|guest|behavio|user|\bux\b|\bcx\b",title,re.I): out.insert(0,"Travel Behavior")
        if re.search(r"survey|voice of|listening",title,re.I): out.insert(0,"Survey Design / Collection")
        out=[x for x in out if x!="Urban Planning"]+["Air Travel & Aviation"]
    elif track in("finance","finance_pt") and not RELEVANT.search(title): out=["Financial Data & Economics"]+[x for x in out if x=="AI / Machine Learning"]
    return list(dict.fromkeys(out)) or ["Transportation Planning"]
def visa(text):
    """Only what the posting says. Silence stays "not disclosed"."""
    t=text or ""; out=[]
    if re.search(r"(not|unable to|cannot|won.t|no longer) (currently |be able to )?(offer|provide|sponsor|support|accept)[^.]{0,60}(sponsor|visa|h-?1b)|without (the need for )?(\w+ ){0,4}sponsorship|not (eligible|available) for[^.]{0,30}sponsorship|(no|not accepting)[^.]{0,20}(visa sponsorship|h-?1b)",t,re.I): out.append("Sponsorship not available")
    elif re.search(r"(visa )?sponsorship (is |may be )?(available|provided|offered)|(will|able to|can|may) (provide |offer )?(visa )?sponsor(ship)?\b",t,re.I): out.append("Sponsorship available")
    if re.search(r"(must be|requires?|required)[^.]{0,30}(a )?(u\.?s\.?|united states) citizen|(u\.?s\.?|united states) citizenship (is )?(required|and)",t,re.I): out.append("US citizenship required")
    if re.search(r"(must (have|hold|obtain)|requires?|ability to obtain)[^.]{0,40}(security )?clearance|(secret|top secret|\bQ\b) clearance",t,re.I): out.append("Security clearance required")
    return out or ["Work authorization requirements not disclosed"]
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
    if s&{"Travel Behavior","Survey Design / Collection"} and pl<.5: pl=.5; why.append("Traveler behavior and survey research")
    if job.get("portuguese"): why.append("Portuguese is an advantage")
    da=.2
    if s&{"Travel Demand Modeling","Transportation Data Science","Activity-Based Modeling","AI / Machine Learning"}: da=.75; why.append("Modeling and data science are central")
    elif s&{"Financial Data & Economics"}: da=.7; why.append("Data and economic analysis, outside transportation")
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
