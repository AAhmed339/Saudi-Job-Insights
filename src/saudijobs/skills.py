"""Job-postings NLP: skill normalisation/extraction and role-family classification.

The postings sample has a `skills` field (tools named in the posting) and a job title; it has
no description and no salary. Skills are normalised with a synonym dictionary and also
extracted from titles; titles are mapped to role families with ordered keyword rules
(English and Arabic). The role classifier is evaluated against a hand-labelled sample
(data/labels/role_labels.csv), see scripts/run_pipeline.py.
"""

from __future__ import annotations

import re

import pandas as pd

# canonical skill: (category, [synonyms/regex fragments])
SKILLS: dict[str, tuple[str, list[str]]] = {
    "SQL": ("Data & BI", [r"\bsql\b", r"t-?sql", r"pl/?sql", r"mysql", r"postgres"]),
    "Python": ("Programming", [r"\bpython\b"]),
    "R": ("Programming", [r"\br\b(?! ?&)", r"\brstudio\b"]),
    "Power BI": ("Data & BI", [r"power ?bi", r"\bdax\b", r"microsoft fabric"]),
    "Tableau": ("Data & BI", [r"tableau"]),
    "Excel": ("Office", [r"\bexcel\b", r"ms excel", r"spreadsheet"]),
    "Qlik": ("Data & BI", [r"\bqlik"]),
    "Looker": ("Data & BI", [r"\blooker\b"]),
    "Spark": ("Data engineering", [r"\bspark\b", r"pyspark", r"databricks"]),
    "Hadoop": ("Data engineering", [r"hadoop", r"\bhive\b"]),
    "ETL": ("Data engineering", [r"\betl\b", r"\belt\b", r"informatica", r"\bssis\b", r"data pipeline"]),
    "Kafka/Airflow": ("Data engineering", [r"kafka", r"airflow"]),
    "NoSQL": ("Data engineering", [r"mongodb", r"redis", r"elasticsearch", r"nosql"]),
    "CI/CD & IaC": ("Cloud", [r"ci/cd", r"terraform", r"jenkins", r"github actions"]),
    "Jira": ("Project management", [r"\bjira\b"]),
    "CFA": ("Finance", [r"\bcfa\b"]),
    "Snowflake": ("Data engineering", [r"snowflake"]),
    "Machine Learning": ("AI", [r"machine learning", r"\bml\b", r"scikit", r"xgboost"]),
    "Deep Learning": ("AI", [r"deep learning", r"tensorflow", r"pytorch", r"keras", r"neural net"]),
    "NLP": ("AI", [r"\bnlp\b", r"natural language"]),
    "Generative AI": ("AI", [r"gen ?ai", r"generative", r"\bllms?\b", r"large language", r"prompt engineering"]),
    "Computer Vision": ("AI", [r"computer vision"]),
    "Statistics": ("Data & BI", [r"statistic"]),
    "AWS": ("Cloud", [r"\baws\b", r"amazon web services"]),
    "Azure": ("Cloud", [r"\bazure\b"]),
    "GCP": ("Cloud", [r"\bgcp\b", r"google cloud"]),
    "Docker/Kubernetes": ("Cloud", [r"docker", r"kubernetes", r"\bk8s\b"]),
    "Java": ("Programming", [r"\bjava\b(?!script)"]),
    "JavaScript": ("Programming", [r"javascript", r"typescript", r"\breact\b", r"angular", r"node\.?js"]),
    "C#/.NET": ("Programming", [r"c#", r"\.net\b"]),
    "SAP": ("ERP", [r"\bsap\b", r"s/4 ?hana"]),
    "Oracle": ("ERP", [r"\boracle\b"]),
    "Salesforce": ("CRM", [r"salesforce"]),
    "Microsoft Dynamics": ("ERP", [r"dynamics"]),
    "Primavera P6": ("Project management", [r"primavera", r"\bp6\b"]),
    "MS Project": ("Project management", [r"ms project", r"microsoft project"]),
    "PMP": ("Project management", [r"\bpmp\b", r"project management professional"]),
    "Agile/Scrum": ("Project management", [r"agile", r"scrum"]),
    "AutoCAD": ("Engineering tools", [r"autocad"]),
    "Revit/BIM": ("Engineering tools", [r"revit", r"\bbim\b"]),
    "SCADA/PLC": ("Engineering tools", [r"scada", r"\bplc\b", r"\bdcs\b"]),
    "Six Sigma/Lean": ("Quality", [r"six sigma", r"\blean\b"]),
    "ISO standards": ("Quality", [r"\biso ?\d{4,5}"]),
    "HSE": ("Quality", [r"\bhse\b", r"nebosh", r"\bosha\b"]),
    "IFRS": ("Finance", [r"\bifrs\b"]),
    "CPA/CMA/ACCA": ("Finance", [r"\bcpa\b", r"\bcma\b", r"\bacca\b", r"\bsocpa\b"]),
    "Cybersecurity": ("Security", [r"cyber", r"\bsiem\b", r"\bsoc\b", r"penetration", r"\bcissp\b", r"\bcisa\b"]),
    "Networking": ("IT infrastructure", [r"\bccna\b", r"\bccnp\b", r"network(ing)?\b", r"cisco"]),
    "Linux": ("IT infrastructure", [r"\blinux\b", r"\bunix\b"]),
    "Arabic": ("Language", [r"\barabic\b"]),
    "English": ("Language", [r"\benglish\b"]),
}
_COMPILED = {k: [re.compile(p, re.IGNORECASE) for p in v[1]] for k, v in SKILLS.items()}
SKILL_CATEGORY = {k: v[0] for k, v in SKILLS.items()}

# Ordered rules: first match wins. Data/AI/BI first so "Data Engineer" is not "Engineering".
ROLE_RULES: list[tuple[str, str]] = [
    ("AI & Machine Learning", r"\b(ai|a\.i\.|artificial intelligence|machine learning|ml|deep learning|nlp|computer vision|gen ?ai|llm)\b|ذكاء اصطناعي|تعلم الآلة"),
    ("Data & BI", r"\bdata\b(?! ?cent)|\banalytics?\b|business intelligence|\bbi\b|power ?bi|tableau|\bstatistic|data scien|reporting analyst|بيانات|ذكاء الأعمال"),
    ("Software & IT", r"software|developer|programmer|devops|cloud|\bit\b|information technology|cyber|security analyst|network engineer|system(s)? admin|infrastructure|full ?stack|back ?end|front ?end|\bsap\b|\berp\b|oracle|database|data ?cent|qa engineer|test engineer|technical program|application development|technical support|helpdesk|تقنية المعلومات|مطور|برمج"),
    ("Finance & Accounting", r"accountant|accounting|accounts? (payable|receivable)|financ|audit|treasur|\btax\b|controller|payroll|credit|invest|actuar|insurance|restructuring|banking|محاسب|مالي|تدقيق"),
    ("Sales & Business Development", r"sales|business development|account manager|account executive|key account|relationship manager|broker|retail|store manager|merchandis|shopper|مبيعات"),
    ("Legal & Compliance", r"legal|lawyer|counsel|compliance|governance|\baml\b|fraud|claim|\brisk\b|قانون|امتثال"),
    ("Hospitality & Food Service", r"chef|\bcook|commis|bartender|barista|waiter|server|\bhost|f&b|banquet|housekeep|front desk|front office|concierge|guest|reservation|\bspa\b|bakery|culinary|steward|attendant|lifeguard|events|ضيافة|طاه"),
    ("Education & Training", r"teacher|faculty|lecturer|professor|tutor|instructor|librar|school|معلم|محاضر"),
    ("Healthcare", r"pediatric|oncolog|cardiolog|surg|hospital|audiolog|endocrin|nurse|nursing|physician|doctor|pharmac|clinical|medical|dentist|radiolog|therap|laborator|ممرض|طبيب|صيدل"),
    ("Engineering", r"engineer|engineering|technician|maintenance|mechanical|electrical|civil|instrument|process|piping|drilling|reservoir|geolog|hse|safety|quality|surveyor|architect|construction|superintendent|commissioning|field specialist|مهندس|فني|صيانة"),
    ("Marketing & Communications", r"marketing|brand|communication|content|social media|public relations|external relations|\bpr\b|media|proposition|تسويق"),
    ("Human Resources", r"\bhr\b|human resources|talent|recruit|learning & development|learning and development|training|people|compensation|موارد بشرية|توظيف"),
    ("Operations & Supply Chain", r"operation|supply chain|logistic|procurement|purchas|warehouse|inventory|stock|planner|planning|contract|fleet|facilit|project coordinator|عمليات|مشتريات|سلاسل الإمداد"),
    ("Skilled Trades & Production", r"welder|pipefitter|rigger|operator|painter|installer|forklift|picker|carpenter|plumber|electrician|driver|production|machin|fabricat|assembler|inspector|security guard|security officer|حارس|سائق|عامل"),
    ("Customer Service & Admin", r"customer|service|receptionist|admin|assistant|coordinator|secretary|clerk|خدمة العملاء|سكرتير|إداري"),
    ("Management", r"director|head of|chief|\bceo\b|\bcfo\b|\bcoo\b|general manager|manager|مدير"),
]
_ROLE_RX = [(n, re.compile(p, re.IGNORECASE)) for n, p in ROLE_RULES]
DATA_AI_BI = {"AI & Machine Learning", "Data & BI"}

CITY_REGION = {
    "riyadh": "RIY", "diriyah": "RIY", "al kharj": "RIY", "jeddah": "MAK", "makkah": "MAK", "mecca": "MAK", "taif": "MAK",
    "rabigh": "MAK", "kaec": "MAK", "king abdullah economic city": "MAK", "thuwal": "MAK", "madinah": "MAD", "medina": "MAD",
    "yanbu": "MAD", "al ula": "MAD", "alula": "MAD", "buraydah": "QAS", "qassim": "QAS", "unaizah": "QAS", "dammam": "EAS", "al khobar": "EAS",
    "khobar": "EAS", "dhahran": "EAS", "jubail": "EAS", "al jubail": "EAS", "al ahsa": "EAS", "hofuf": "EAS", "ras tanura": "EAS",
    "abqaiq": "EAS", "qatif": "EAS", "hafar al batin": "EAS", "ras al khair": "EAS", "abha": "ASI", "khamis mushait": "ASI",
    "tabuk": "TAB", "neom": "TAB", "umluj": "TAB", "duba": "TAB", "hail": "HAI", "arar": "NOR", "turaif": "NOR",
    "jazan": "JAZ", "jizan": "JAZ", "najran": "NAJ", "al baha": "BAH", "sakaka": "JOU", "al jouf": "JOU",
}


def normalise_skill(raw: str) -> str | None:
    raw = raw.strip()
    for name, rxs in _COMPILED.items():
        if any(rx.search(raw) for rx in rxs):
            return name
    return None


def extract_skills(skills_field: str | float | None, title: str = "") -> list[str]:
    """Canonical skills from the postings' skills field plus any named in the title. Unknown skills are dropped."""
    found: list[str] = []
    parts = [] if not isinstance(skills_field, str) else re.split(r"[;,|]", skills_field)
    for part in parts:
        s = normalise_skill(part)
        if s and s not in found:
            found.append(s)
    for name, rxs in _COMPILED.items():
        if name not in found and name not in ("English", "Arabic", "R") and any(rx.search(title or "") for rx in rxs):
            found.append(name)
    return found


def unknown_skills(skills_field) -> list[str]:
    parts = [] if not isinstance(skills_field, str) else [p.strip() for p in re.split(r"[;,|]", skills_field) if p.strip()]
    return [p for p in parts if normalise_skill(p) is None]


def role_family(title: str) -> str:
    t = str(title or "")
    for name, rx in _ROLE_RX:
        if rx.search(t):
            return name
    return "Other"


def city_region(city) -> str | None:
    if not isinstance(city, str):
        return None
    key = re.sub(r"[-_]", " ", city.strip().lower())
    return CITY_REGION.get(key) or CITY_REGION.get(re.sub(r"^al ", "", key))


def prepare_postings(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean postings; returns (postings, posting_skill bridge)."""
    d = df.copy()
    d.insert(0, "posting_id", range(1, len(d) + 1))
    d["title"] = d["title"].astype(str).str.strip()
    d["role_family"] = d["title"].map(role_family)
    d["is_data_ai_bi"] = d["role_family"].isin(DATA_AI_BI)
    d["region_code"] = d["city"].map(city_region)
    d["nationals_only"] = d["nationalsOnly"].astype(str).str.lower().eq("true")
    d["experience_min"] = pd.to_numeric(d["experienceYearsMin"], errors="coerce")
    d["date_posted"] = pd.to_datetime(d["datePosted"], errors="coerce").dt.date
    d["has_skills_field"] = d["skills"].notna() & d["skills"].astype(str).str.strip().ne("")
    d["has_salary"] = False  # the source publishes no salary field (documented limitation)
    bridge = [(pid, s, SKILL_CATEGORY[s]) for pid, sk, ti in zip(d.posting_id, d.skills, d.title)
              for s in extract_skills(sk, ti)]
    b = pd.DataFrame(bridge, columns=["posting_id", "skill", "category"])
    keep = ["posting_id", "company", "title", "city", "country", "region_code", "seniority", "experience_min",
            "department", "employmentType", "workArrangement", "nationals_only", "role_family", "is_data_ai_bi",
            "has_skills_field", "has_salary", "date_posted", "url"]
    return d[keep].rename(columns={"employmentType": "employment_type", "workArrangement": "work_arrangement"}), b
