"""WISER API - persistent workforce decision-support backend."""
from contextlib import asynccontextmanager
from pathlib import Path
import json, os, sqlite3
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, EmailStr, ConfigDict

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("WISER_DB_PATH", ROOT / "wiser.db"))


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS employees (
          id INTEGER PRIMARY KEY AUTOINCREMENT, employee_code TEXT UNIQUE,
          name TEXT NOT NULL, department TEXT NOT NULL, project TEXT DEFAULT '',
          skills TEXT NOT NULL, interests TEXT DEFAULT '', experience REAL DEFAULT 0,
          availability TEXT DEFAULT 'Available', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS applicants (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT DEFAULT '',
          role TEXT NOT NULL, experience REAL DEFAULT 0, skills TEXT NOT NULL,
          education TEXT DEFAULT '', certifications TEXT DEFAULT '', assessment_score REAL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS dependencies (
          id INTEGER PRIMARY KEY AUTOINCREMENT, skill TEXT NOT NULL,
          people INTEGER NOT NULL CHECK(people >= 0), criticality TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS volunteers (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          current_project TEXT NOT NULL, target_project TEXT NOT NULL,
          department TEXT DEFAULT '', skills TEXT NOT NULL, reason TEXT DEFAULT '',
          fit INTEGER NOT NULL, status TEXT DEFAULT 'Pending review',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS decisions (
          id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL,
          recommendation TEXT NOT NULL, inputs TEXT NOT NULL, reasons TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS roi_calculations (
          id INTEGER PRIMARY KEY AUTOINCREMENT, program TEXT NOT NULL,
          cost REAL NOT NULL, benefit REAL NOT NULL, employees INTEGER NOT NULL,
          period TEXT NOT NULL, roi REAL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        # Seed realistic demo records once so the supplied prototype remains populated.
        if db.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0:
            db.executemany("INSERT INTO employees(employee_code,name,department,project,skills,interests,experience) VALUES(?,?,?,?,?,?,?)", [
              ("W-0241","Avni Sharma","Engineering","Platform Refresh","Python, JavaScript, APIs","Data analytics",2),
              ("W-0238","Rohan Kapoor","Operations","Process Excellence","Excel, reporting, communication","Data analytics",3),
              ("W-0217","Meera Patel","People & Culture","People Operations","Recruitment, communication, Excel","Project management",4),
              ("W-0226","Kabir Singh","Product","Customer Insights","Research, SQL, product planning","Data analytics",3)])
        if db.execute("SELECT COUNT(*) FROM applicants").fetchone()[0] == 0:
            db.executemany("INSERT INTO applicants(name,role,experience,skills) VALUES(?,?,?,?)", [
              ("Ishita Verma","QA Analyst",1,"Manual testing, Excel, documentation"),
              ("Arjun Nair","Data Analyst",2,"SQL, Excel, Power BI"),
              ("Sana Khan","Full Stack Developer",1.5,"JavaScript, APIs, Python")])
        if db.execute("SELECT COUNT(*) FROM dependencies").fetchone()[0] == 0:
            db.executemany("INSERT INTO dependencies(skill,people,criticality) VALUES(?,?,?)", [
              ("Data analytics",2,"High"),("Cloud infrastructure",1,"High"),
              ("Customer reporting",4,"Medium"),("Release management",2,"High")])


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="WISER API", version="1.0.0", description="Workforce intelligence and resource optimisation API", lifespan=lifespan)
origins = os.getenv("WISER_CORS_ORIGINS", "*").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

class EmployeeIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    employee_code: Optional[str] = Field(default=None, max_length=40)
    department: str = Field(min_length=1, max_length=100)
    project: str = Field(default="", max_length=150)
    skills: str = Field(min_length=1, max_length=2000)
    interests: str = Field(default="", max_length=1000)
    experience: float = Field(default=0, ge=0, le=80)
    availability: str = Field(default="Available", max_length=40)

class ApplicantIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(default="", max_length=254)
    role: str = Field(min_length=1, max_length=120)
    experience: float = Field(default=0, ge=0, le=80)
    skills: str = Field(min_length=1, max_length=2000)
    education: str = ""
    certifications: str = ""
    assessment_score: Optional[float] = Field(default=None, ge=0, le=100)

class DependencyIn(BaseModel):
    skill: str = Field(min_length=1, max_length=120)
    people: int = Field(ge=0, le=100000)
    criticality: str = Field(pattern="^(High|Medium|Low)$")

class VolunteerIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    current_project: str = Field(min_length=1, max_length=150)
    target_project: str = Field(min_length=1, max_length=150)
    department: str = ""
    skills: str = Field(min_length=1, max_length=2000)
    reason: str = Field(default="", max_length=2000)

class VolunteerStatus(BaseModel):
    status: str = Field(pattern="^(Pending review|Approved|Declined|Needs training)$")

class DecisionIn(BaseModel):
    role: str = Field(default="this role", max_length=120)
    hire_cost: float = Field(ge=0)
    training_cost: float = Field(ge=0)
    hire_months: float = Field(ge=0, le=120)
    training_months: float = Field(ge=0, le=120)
    internal_match: float = Field(ge=0, le=100)
    urgency: str = Field(default="normal", pattern="^(normal|high)$")

class ROIIn(BaseModel):
    program: str = Field(default="Training programme", max_length=150)
    cost: float = Field(ge=0)
    benefit: float = Field(ge=0)
    employees: int = Field(ge=1, le=100000)
    period: str = Field(default="3 months", max_length=40)

class TeamIn(BaseModel):
    project: str = Field(default="Project", max_length=150)
    required_skills: list[str] = Field(min_length=1, max_length=50)
    team_size: int = Field(ge=1, le=20)
    priority: str = Field(default="match", pattern="^(match|diversity)$")


def rows(table, order="id DESC"):
    with connect() as db:
        return [dict(r) for r in db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()]

def get_one(table, item_id):
    with connect() as db:
        r = db.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
        return dict(r) if r else None

def clean_employee(r):
    r["record_id"] = r["id"]
    r["id"] = r.pop("employee_code") or f"W-{r['id']:04d}"
    return r

def clean_volunteer(r):
    r["currentProject"] = r.pop("current_project")
    r["targetProject"] = r.pop("target_project")
    return r

@app.get("/api/health")
def health():
    with connect() as db: db.execute("SELECT 1")
    return {"status":"ok", "service":"WISER API", "database":"connected"}

@app.get("/api/dashboard")
def dashboard():
    with connect() as db:
        employees = db.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        applicants = db.execute("SELECT COUNT(*) FROM applicants").fetchone()[0]
        volunteers = db.execute("SELECT COUNT(*) FROM volunteers WHERE status='Pending review'").fetchone()[0]
        deps = [dict(x) for x in db.execute("SELECT * FROM dependencies ORDER BY people ASC LIMIT 5")]
        recent = [dict(x) for x in db.execute("SELECT name,department,project,skills FROM employees ORDER BY id DESC LIMIT 5")]
    return {"employee_count":employees,"applicant_count":applicants,"pending_volunteers":volunteers,
            "high_risk_dependencies":[d for d in deps if d["people"] <= 1],"recent_employees":recent}

@app.get("/api/employees")
def list_employees(q: Optional[str]=None, department: Optional[str]=None):
    data = rows("employees")
    if q: data=[x for x in data if q.lower() in " ".join(str(x.get(k,"")) for k in ("name","department","project","skills")).lower()]
    if department: data=[x for x in data if x["department"].lower()==department.lower()]
    return [clean_employee(x) for x in data]

@app.post("/api/employees", status_code=201)
def create_employee(item: EmployeeIn):
    try:
        with connect() as db:
            cur=db.execute("INSERT INTO employees(employee_code,name,department,project,skills,interests,experience,availability) VALUES(?,?,?,?,?,?,?,?)",
              (item.employee_code,item.name.strip(),item.department.strip(),item.project,item.skills,item.interests,item.experience,item.availability))
            new_id=cur.lastrowid
    except sqlite3.IntegrityError as e: raise HTTPException(409,"Employee code already exists") from e
    return clean_employee(get_one("employees",new_id))

@app.put("/api/employees/{item_id}")
def update_employee(item_id:int,item:EmployeeIn):
    if not get_one("employees",item_id): raise HTTPException(404,"Employee not found")
    try:
        with connect() as db: db.execute("UPDATE employees SET employee_code=?,name=?,department=?,project=?,skills=?,interests=?,experience=?,availability=? WHERE id=?",
          (item.employee_code,item.name.strip(),item.department.strip(),item.project,item.skills,item.interests,item.experience,item.availability,item_id))
    except sqlite3.IntegrityError as e: raise HTTPException(409,"Employee code already exists") from e
    return clean_employee(get_one("employees",item_id))

@app.delete("/api/employees/{item_id}", status_code=204)
def delete_employee(item_id:int):
    with connect() as db: cur=db.execute("DELETE FROM employees WHERE id=?",(item_id,))
    if not cur.rowcount: raise HTTPException(404,"Employee not found")

@app.get("/api/applicants")
def list_applicants(q:Optional[str]=None):
    data=rows("applicants")
    return [x for x in data if not q or q.lower() in " ".join(str(v) for v in x.values()).lower()]

@app.post("/api/applicants",status_code=201)
def create_applicant(item:ApplicantIn):
    with connect() as db:
        cur=db.execute("INSERT INTO applicants(name,email,role,experience,skills,education,certifications,assessment_score) VALUES(?,?,?,?,?,?,?,?)",
          (item.name.strip(),item.email,item.role.strip(),item.experience,item.skills,item.education,item.certifications,item.assessment_score))
        new_id=cur.lastrowid
    return get_one("applicants",new_id)

@app.put("/api/applicants/{item_id}")
def update_applicant(item_id:int,item:ApplicantIn):
    if not get_one("applicants",item_id): raise HTTPException(404,"Applicant not found")
    with connect() as db: db.execute("UPDATE applicants SET name=?,email=?,role=?,experience=?,skills=?,education=?,certifications=?,assessment_score=? WHERE id=?",
      (item.name.strip(),item.email,item.role.strip(),item.experience,item.skills,item.education,item.certifications,item.assessment_score,item_id))
    return get_one("applicants",item_id)

@app.delete("/api/applicants/{item_id}",status_code=204)
def delete_applicant(item_id:int):
    with connect() as db: cur=db.execute("DELETE FROM applicants WHERE id=?",(item_id,))
    if not cur.rowcount: raise HTTPException(404,"Applicant not found")

@app.post("/api/decisions/compare")
def compare_decision(item:DecisionIn):
    reskill = item.internal_match >= 65 and item.training_cost <= item.hire_cost and (item.urgency != "high" or item.training_months <= item.hire_months)
    recommendation="Reskill" if reskill else "Hire / further review"
    reasons=[]
    reasons.append("Internal skill match is at least 65%." if item.internal_match>=65 else "Internal skill match is below the 65% rule threshold.")
    reasons.append("Training cost is no higher than hiring cost." if item.training_cost<=item.hire_cost else "Training cost is higher than hiring cost.")
    if item.urgency=="high": reasons.append("High urgency: reskilling must take no longer than hiring." if item.training_months<=item.hire_months else "High urgency favours the faster hiring route.")
    result={"role":item.role,"recommendation":recommendation,"reskill_preferred":reskill,"cost_difference":abs(item.hire_cost-item.training_cost),
      "hire_cost":item.hire_cost,"training_cost":item.training_cost,"reasons":reasons,
      "disclaimer":"Rule-based decision support only. An authorised person must review the evidence and make the final decision."}
    with connect() as db:
        cur=db.execute("INSERT INTO decisions(role,recommendation,inputs,reasons) VALUES(?,?,?,?)",(item.role,recommendation,item.model_dump_json(),json.dumps(reasons)))
        result["id"]=cur.lastrowid
    return result

@app.post("/api/training/roi")
def training_roi(item:ROIIn):
    roi=None if item.cost==0 and item.benefit==0 else (None if item.cost==0 else round(((item.benefit-item.cost)/item.cost)*100,2))
    result={"program":item.program,"cost":item.cost,"benefit":item.benefit,"employees":item.employees,"period":item.period,
            "roi_percent":roi,"net_benefit":round(item.benefit-item.cost,2),"break_even":item.benefit>=item.cost,
            "note":"ROI = (estimated benefit − training cost) ÷ training cost × 100. This is an estimate based on the inputs."}
    with connect() as db:
        cur=db.execute("INSERT INTO roi_calculations(program,cost,benefit,employees,period,roi) VALUES(?,?,?,?,?,?)",(item.program,item.cost,item.benefit,item.employees,item.period,roi))
        result["id"]=cur.lastrowid
    return result

@app.post("/api/teams/recommend")
def recommend_team(item:TeamIn):
    req=[s.strip().lower() for s in item.required_skills if s.strip()]
    if not req: raise HTTPException(422,"At least one non-empty required skill is needed")
    people=list_employees()
    ranked=[]
    for person in people:
        own=[s.strip().lower() for s in person["skills"].split(",") if s.strip()]
        matched=[r for r in req if any(r==s or r in s or s in r for s in own)]
        ranked.append({**person,"matched_skills":matched,"score":round(len(matched)/len(req)*100),"department":person["department"]})
    ranked.sort(key=lambda p:(-p["score"],p["name"]))
    if item.priority=="diversity":
        selected=[]; remaining=ranked[:]
        while remaining and len(selected)<item.team_size:
            used={x["department"] for x in selected}
            candidate=next((x for x in remaining if x["department"] not in used),remaining[0])
            selected.append(candidate); remaining.remove(candidate)
    else: selected=ranked[:item.team_size]
    return {"project":item.project,"required_skills":req,"team":selected,"coverage_percent":round(sum(bool(x["score"]) for x in selected)/max(1,len(req))*100),
            "note":"Keyword-based preliminary matching. Check proficiency, workload, availability and manager input before assignment."}

@app.get("/api/dependencies")
def list_dependencies(): return rows("dependencies")
@app.post("/api/dependencies",status_code=201)
def create_dependency(item:DependencyIn):
    with connect() as db:
        cur=db.execute("INSERT INTO dependencies(skill,people,criticality) VALUES(?,?,?)",(item.skill.strip(),item.people,item.criticality)); new_id=cur.lastrowid
    return get_one("dependencies",new_id)
@app.delete("/api/dependencies/{item_id}",status_code=204)
def delete_dependency(item_id:int):
    with connect() as db: cur=db.execute("DELETE FROM dependencies WHERE id=?",(item_id,))
    if not cur.rowcount: raise HTTPException(404,"Dependency record not found")

@app.get("/api/volunteers")
def list_volunteers(): return [clean_volunteer(x) for x in rows("volunteers")]
@app.post("/api/volunteers",status_code=201)
def create_volunteer(item:VolunteerIn):
    skills=[s.strip().lower() for s in item.skills.split(",") if s.strip()]
    target=(item.target_project+" "+item.reason).lower()
    fit=min(100,round((sum(any(s in target for s in [skill]) for skill in skills)/max(1,len(skills)))*55+45))
    with connect() as db:
        cur=db.execute("INSERT INTO volunteers(name,current_project,target_project,department,skills,reason,fit) VALUES(?,?,?,?,?,?,?)",
          (item.name.strip(),item.current_project,item.target_project,item.department,item.skills,item.reason,fit)); new_id=cur.lastrowid
    return clean_volunteer(get_one("volunteers",new_id))
@app.patch("/api/volunteers/{item_id}/status")
def update_volunteer_status(item_id:int,item:VolunteerStatus):
    with connect() as db: cur=db.execute("UPDATE volunteers SET status=? WHERE id=?",(item.status,item_id))
    if not cur.rowcount: raise HTTPException(404,"Volunteer request not found")
    return clean_volunteer(get_one("volunteers",item_id))

@app.get("/api/decisions")
def decision_history(): return rows("decisions")
@app.get("/api/training/roi/history")
def roi_history(): return rows("roi_calculations")

@app.get("/")
def root(): return {"message":"WISER API is running","docs":"/docs","health":"/api/health"}
