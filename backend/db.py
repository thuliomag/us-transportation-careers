"""Database schema. SQLite by default; set DATABASE_URL=postgresql+psycopg://user:pw@host/db for PostgreSQL."""
import json, os, pathlib
from sqlalchemy import (JSON, Boolean, Column, Float, ForeignKey, Integer, MetaData, String, Table, Text, UniqueConstraint, create_engine, select)
ROOT=pathlib.Path(__file__).resolve().parents[1]
URL=os.getenv("DATABASE_URL",f"sqlite:///{ROOT/'careers.db'}")
engine=create_engine(URL,future=True); md=MetaData(); S=String; C=Column
employers=Table("employers",md,C("employer_id",S,primary_key=True),C("employer_name",S,nullable=False),C("employer_type",S,index=True),C("industry",S),C("subcategory",S),C("city",S),C("state",S,index=True),
 C("official_website",S),C("careers_url",S),C("ats_provider",S),C("ats_config",JSON),C("research_focus",Text),C("departments",Text),C("overview",Text),C("link_checked",Boolean,default=False),C("last_checked",S),C("search_status",S,default="Not yet searched",index=True),C("search_note",Text),C("record",JSON))
jobs=Table("jobs",md,C("job_id",S,primary_key=True),C("employer_id",S,ForeignKey("employers.employer_id"),nullable=False,index=True),C("official_job_id",S,nullable=False),C("official_job_title",S,nullable=False),
 C("job_description",Text),C("responsibilities",JSON),C("qualifications",JSON),C("primary_category",S,index=True),C("secondary_categories",JSON),C("specialization",JSON),C("city",S),C("state",S,index=True),C("latitude",Float),C("longitude",Float),
 C("salary_min",Integer),C("salary_max",Integer),C("salary_type",S),C("seniority",S),C("education",JSON),C("work_arrangement",S),C("employment_type",S),C("visa_information",JSON),C("date_posted",S),C("application_deadline",S),
 C("official_application_url",Text,nullable=False),C("verification_status",S,index=True),C("first_seen",S),C("last_verified",S),C("date_closed",S),C("match_score",Integer),C("record",JSON,nullable=False),
 UniqueConstraint("employer_id","official_job_id",name="uq_employer_official_job"))
job_skills=Table("job_skills",md,C("job_id",S,ForeignKey("jobs.job_id",ondelete="CASCADE"),primary_key=True),C("skill_name",S,primary_key=True),C("skill_category",S))
search_history=Table("search_history",md,C("id",Integer,primary_key=True,autoincrement=True),C("employer_id",S,ForeignKey("employers.employer_id"),index=True),C("search_timestamp",S),C("search_result_count",Integer),C("search_success",Boolean),C("errors",Text),C("notes",Text))
refresh_runs=Table("refresh_runs",md,C("id",Integer,primary_key=True,autoincrement=True),C("started",S),C("finished",S),C("employers_checked",Integer),C("new",Integer),C("closed",Integer),C("failed",Integer))

def row(j):
    """`record` keeps the full document the dashboard reads; the other columns make it queryable."""
    m={"job_description":"description","specialization":"specializations","visa_information":"visa"}
    r={c.name:j.get(m.get(c.name,c.name)) for c in jobs.c if c.name not in("record","match_score")}
    return {**r,"match_score":j["match"]["score"],"record":j}
def save_job(cx,j):
    cx.execute(jobs.delete().where(jobs.c.job_id==j["job_id"])) if cx.dialect.name!="sqlite" else None
    cx.execute(job_skills.delete().where(job_skills.c.job_id==j["job_id"])); cx.execute(jobs.delete().where(jobs.c.job_id==j["job_id"])); cx.execute(jobs.insert().values(**row(j)))
    sk=list(dict.fromkeys(j.get("skills",[])))
    if sk: cx.execute(job_skills.insert(),[dict(job_id=j["job_id"],skill_name=s,skill_category="named in posting") for s in sk])
def init(force=False):
    if force: md.drop_all(engine)
    md.create_all(engine)
    with engine.begin() as cx:
        if cx.execute(select(employers.c.employer_id).limit(1)).first(): return
        L=lambda n: json.loads((ROOT/"data"/n).read_text())
        conf=json.loads((ROOT/"data/portals.json").read_text())
        cx.execute(employers.insert(),[{**{c.name:e.get(c.name) for c in employers.c},"industry":e.get("group"),"link_checked":bool(e.get("link_checked")),"ats_config":conf.get(e["employer_id"]),"record":e} for e in L("employers.json")])
        for j in L("jobs.json"): save_job(cx,j)
        for r in json.loads((ROOT/"data/meta.json").read_text()).get("runs",[]): cx.execute(refresh_runs.insert().values(started=r["at"],employers_checked=r["checked"],failed=r["failed"],new=r["new"],closed=r["closed"]))
        ids={e["employer_id"] for e in L("employers.json")}
        cx.execute(search_history.insert(),[{k:h.get(k) for k in("employer_id","search_timestamp","search_result_count","search_success","errors","notes")} for h in L("search_history.json") if h["employer_id"] in ids])
def sync():
    """Reload the database from data/*.json after a run."""
    with engine.begin() as cx:
        for t in reversed(md.sorted_tables): cx.execute(t.delete())
    init()
def dataset(name):
    with engine.connect() as cx:
        if name=="jobs": return [r[0] for r in cx.execute(select(jobs.c.record))]
        return [r[0] for r in cx.execute(select(employers.c.record))]
