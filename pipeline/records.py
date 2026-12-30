"""Turns a raw posting into a job record, merging with what is already known. Used by pipeline/run.py."""
import datetime as dt, hashlib, re
from pipeline import classify as C
STATES=dict(zip("Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming,District of Columbia".split(","),"AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()))
def place(loc,emp):
    loc=(loc or "").split(";")[0]; m=re.search(r"\b([A-Z]{2})\b(?!\w)",loc); st=m[1] if m and m[1] in STATES.values() else next((a for n,a in STATES.items() if n in loc),None)
    city=loc.split(",")[0].strip() if "," in loc and not re.search(r"\d",loc.split(",")[0]) else None
    return (city,st) if st else (city or emp.city, emp.state if emp.employer_type in("MPO","State Government","Local Government","Transit Agency") else None)
FOREIGN=re.compile(r"canada|ontario|quebec|british columbia|alberta|united kingdom|\bUK\b|england|london|ireland|india|bangalore|bengaluru|hyderabad|pune|philippines|manila|australia|sydney|melbourne|new zealand|germany|berlin|munich|france|paris|spain|poland|romania|portugal|italy|netherlands|sweden|denmark|norway|finland|china|shanghai|beijing|japan|tokyo|korea|singapore|hong kong|taiwan|mexico(?! beach)|brazil|colombia|chile|argentina|peru|israel|dubai|emirates|saudi|qatar|egypt|kenya|nigeria|south africa|turkey|vietnam|thailand|malaysia|indonesia|hungary|czech|switzerland|austria|belgium",re.I)
def in_us(loc):
    if not loc or re.search(r"(?i)united states|\bnew mexico\b|\bUSA\b|\bU\.S\.",loc): return True
    if re.search(r",\s*("+"|".join(STATES.values())+r")\b(?!.*canada)",loc): return True
    return not FOREIGN.search(loc)
def key(eid,oid): return hashlib.sha1(f"{eid}|{oid}".encode()).hexdigest()[:10]
norm=lambda i: re.sub(r"-\d$","",i)        # NEOGOV shows the same job as 5410851 and 5410851-0
def build(raw,emp,now,old=None):
    today=dt.date.fromisoformat(now[:10]); j=dict(old or {}); fresh={k:v for k,v in raw.items() if v not in(None,"") and k not in("title","url","location","description")}
    if old and not old.get("classified_by"): fresh={k:v for k,v in fresh.items() if k in("closes_text","application_deadline") or k not in old}   # never overwrite curated fields
    if old and old.get("evidence")=="full": fresh.pop("closes_text",None)
    j.update(fresh)
    if not old:
        city,st=place(raw.get("location"),emp); t=raw["title"]; d=raw.get("description") or ""
        j.update(job_id=key(emp.employer_id,raw["official_job_id"]),employer_id=emp.employer_id,official_job_title=t,official_application_url=raw["url"],city=city,state=st,first_seen=now[:10],seniority=C.seniority(t),specializations=C.specialize(t),
                 evidence="full" if len(d)>400 else "listing",source=emp.ats_provider or "Official portal",location_note=raw.get("location") if raw.get("location") and raw.get("location") not in (f"{city}, {st}",) else None,classified_by="title rules",visa=["Work authorization requirements not disclosed"])
        if d: j["description"]=d[:1500]
        ed=[]
        if re.search(r"ph\.?\s?d",d,re.I): ed.append("PhD")
        if ed: j["education"]=ed
    j.pop("verification_override",None); j.pop("date_closed",None); j["last_verified"]=now
    j["salary_min"]=C.annual(j.get("pay_min"),j.get("pay_unit")); j["salary_max"]=C.annual(j.get("pay_max"),j.get("pay_unit")); j["salary_type"]=j.get("pay_unit")
    if raw.get("closes_text"): j["close_estimate"]=C.close_estimate(raw["closes_text"],today)
    j["primary_category"],j["secondary_categories"]=C.categories(j["specializations"]); j["verification_status"]=C.status(j,today)
    if not old or old.get("classified_by")=="title rules": j["match"]=C.match(j)      # curated jobs keep the score and reasons they were given
    return {k:v for k,v in j.items() if v not in(None,"",[])}
