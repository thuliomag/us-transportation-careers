"""Turns a raw posting into a job record, merging with what is already known. Used by pipeline/run.py."""
import datetime as dt, hashlib, re
from pipeline import classify as C
STATES=dict(zip("Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming,District of Columbia".split(","),"AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()))
CITY={"Miami":"FL","Durham":"NC","Palo Alto":"CA","San Francisco":"CA","Washington DC":"DC","New York":"NY","New York City":"NY","Coral Gables":"FL","Seattle":"WA","Austin":"TX","Boston":"MA","Dallas":"TX","Atlanta":"GA","Chicago":"IL","Orlando":"FL"}
def place(loc,emp):
    loc=(loc or "").split(";")[0].split("|")[0].strip(); m=re.match(r"(?:USA?|United States)\s*[,-]\s*(.+)",loc); loc=m[1] if m else loc
    c0=loc.split(',')[0].strip()
    if re.match(r'washington,?\s*(d\.?\s?c|district)|washington$',loc,re.I): return 'Washington','DC'
    if loc in CITY or (c0 in CITY and not re.search(r',\s*([A-Z]{2})\b(?<!US)',loc)): return c0,CITY[c0]
    m=re.search(r"\b([A-Z]{2})\b(?!\w)",loc); st=m[1] if m and m[1] in STATES.values() else next((a for n,a in STATES.items() if n in loc),None)
    city=loc.split(",")[0].strip() if "," in loc and not re.search(r"\d",loc.split(",")[0]) else None
    local=emp.employer_type in("MPO","State Government","Local Government","Transit Agency")      # a company's head office is not a job location
    return (city,st) if st else (city or (emp.city if local else None), emp.state if local else None)
FOREIGN=re.compile(r"canada|,\s*(?!USA)[A-Z]{3}$|,\s*(SK|MB|NS|NB|NL|NT|YT|PE)\b|,\s*(BC|ON|QC|AB)\b|vancouver(?!,? (wa|washington))|benelux|nordic|karlsruhe|birmingham, (uk|eng)|ontario|quebec|british columbia|alberta|united kingdom|\bUK\b|england|london|ireland|india|bangalore|bengaluru|hyderabad|pune|philippines|manila|australia|sydney|melbourne|new zealand|germany|berlin|munich|france|paris|spain|poland|romania|portugal|italy|netherlands|sweden|denmark|norway|finland|china|shanghai|beijing|japan|tokyo|korea|singapore|hong kong|taiwan|mexico(?! beach)|brazil|colombia|chile|argentina|peru|israel|dubai|emirates|saudi|qatar|egypt|kenya|nigeria|south africa|turkey|vietnam|thailand|malaysia|indonesia|hungary|czech|switzerland|austria|belgium|s[aã]o paulo|bogot|toronto|montr[eé]al|buenos aires|montevideo|barcelona|madrid|toulouse|hamburg",re.I)
US=re.compile(r"united states|\bUSA?\b|\bU\.S\.|\b("+"|".join(STATES)+r")\b|,\s*("+"|".join(STATES.values())+r")\b|\b("+"|".join(CITY)+r")\b")
def in_us(loc,strict=False):
    """strict: for employers based abroad or hiring worldwide, a US place has to be named."""
    if strict: return bool(loc and US.search(loc))
    if loc and US.search(loc) and re.search(r"\b("+"|".join(n for n in STATES if n not in("Georgia","Washington"))+r")\b",loc): return True
    if not loc or re.search(r"(?i)united states|\bnew mexico\b|\bUSA\b|\bU\.S\.",loc): return True
    if re.search(r",\s*("+"|".join(STATES.values())+r")\b(?!.*canada)",loc): return True
    return not FOREIGN.search(loc)
def key(eid,oid): return hashlib.sha1(f"{eid}|{oid}".encode()).hexdigest()[:10]
norm=lambda i: re.sub(r"-\d$","",i)        # NEOGOV shows the same job as 5410851 and 5410851-0
SPOT=re.compile(r"\b((?:[A-Z][a-zA-Z.'-]+ ){0,2}[A-Z][a-zA-Z.'-]+),\s*("+"|".join(list(STATES)+list(STATES.values()))+r")\b")
JOBWORDS=re.compile(r'^((Programming|Analysis|Planning|Programs|Services|Development|Policy|Modeling|Research|Data|Design|Operations|Consultant|Specialist|Coordinator|Scientist|City of|Full|Part|Time|Remote|Hybrid|Project|Program|Senior|Lead|Principal|Engineer|Engineering|Manager|Planner|Leader|Analyst|Director|Transportation|Location|Office|Address|In|Job|City|Locations|US|USA|Primary)\s+)+(?=[A-Z])')
def town(c):
    """'Programming Houston' -> 'Houston': job words can run into the city when a page is read as plain text."""
    c=JOBWORDS.sub("",c); return c.title() if c.isupper() else c
def spot(t):
    """The first US place named in a posting, when the list page did not show one."""
    m=re.search(r"(?:locations?|office|based in|job site)\W{1,4}(.{0,120})",t,re.I); m=(m and SPOT.search(m[1])) or SPOT.search(t[:2500]); return f"{town(m[1])}, {STATES.get(m[2],m[2])}" if m else None
def apply_text(j,t):
    """Facts stated in the full posting, for jobs that were found by the search rather than read by hand."""
    if j.get("classified_by")!="title rules": return
    j["evidence"]="full"; j["visa"]=C.visa(t)
    if C.PT.search(t): j["portuguese"]=True
    ed=[]
    if re.search(r"ph\.?\s?d\.?[^.]{0,30}required|requires? (a )?ph\.?\s?d",t,re.I): ed.append("PhD Required")
    elif re.search(r"ph\.?\s?d|doctora",t,re.I): ed.append("PhD Preferred")
    if re.search(r"master.?s",t,re.I): ed.append("Master's")
    if re.search(r"bachelor.?s",t,re.I): ed.append("Bachelor's")
    if ed: j["education"]=ed
    m=re.search(r"(\d{1,2})\s*\+?\s*(?:or more |to \d+ |[-–] ?\d+ )?years?[^.]{0,40}experience",t,re.I)
    if m and int(m[1])<=20: j["experience"]=m[0][:90]
    if not j.get("work_arrangement"):
        w=re.search(r"\b(hybrid|fully remote|100% remote|remote position|remote opportunity|work remotely)\b",t,re.I)
        if w: j["work_arrangement"]="Hybrid" if w[1].lower()=="hybrid" else "Remote"
def build(raw,emp,now,old=None):
    today=dt.date.fromisoformat(now[:10]); j=dict(old or {}); fresh={k:v for k,v in raw.items() if v not in(None,"") and k not in("title","url","location","description","_text")}
    if old and not old.get("classified_by"): fresh={k:v for k,v in fresh.items() if k in("closes_text","application_deadline") or k not in old}   # never overwrite curated fields
    if old and old.get("evidence")=="full": fresh.pop("closes_text",None)
    j.update(fresh)
    if not old:
        city,st=place(raw.get("location"),emp); t=raw["title"]; d=raw.get("description") or ""
        j.update(job_id=key(emp.employer_id,raw["official_job_id"]),employer_id=emp.employer_id,official_job_title=t,official_application_url=raw["url"],city=city,state=st,first_seen=now[:10],seniority=C.seniority(t),specializations=C.specialize(t,getattr(emp,"track",None)),
                 evidence="full" if len(d)>400 else "listing",source=emp.ats_provider or "Official portal",location_note=raw.get("location") if raw.get("location") and raw.get("location") not in (f"{city}, {st}",) else None,classified_by="title rules",visa=["Work authorization requirements not disclosed"])
        if emp.portuguese: j["portuguese"]=True
        if d: j["description"]=d[:1500]
        ed=[]
        if re.search(r"ph\.?\s?d",d,re.I): ed.append("PhD")
        if ed: j["education"]=ed
    if old and old.get("classified_by")=="title rules" and not j.get("state") and raw.get("location"):
        c,s_=place(raw["location"],emp)
        if s_: j.update(state=s_,city=c); j.pop("location_note",None)
    if not j.get("state") and not j.get("location_note") and not old: j["location_note"]="Location not shown in the list; see the posting"
    j.pop("verification_override",None); j.pop("date_closed",None); j["last_verified"]=now
    j["salary_min"]=C.annual(j.get("pay_min"),j.get("pay_unit")); j["salary_max"]=C.annual(j.get("pay_max"),j.get("pay_unit")); j["salary_type"]=j.get("pay_unit")
    if raw.get("_text"): apply_text(j,raw["_text"])
    if raw.get("closes_text"): j["close_estimate"]=C.close_estimate(raw["closes_text"],today)
    j["primary_category"],j["secondary_categories"]=C.categories(j["specializations"]); j["verification_status"]=C.status(j,today)
    if not old or old.get("classified_by")=="title rules": j["match"]=C.match(j)      # curated jobs keep the score and reasons they were given
    return {k:v for k,v in j.items() if v not in(None,"",[])}
