"""Generate synthetic CVs and job descriptions for the demo. ALL DATA IS FAKE.

Outputs:
  data/cvs.jsonl  one CV per line (random population + planted test candidates)
  data/jobs.json  five job descriptions, each with filters and ground-truth labels

Planted candidates per job:
  3 "relevant" CVs  - genuinely suitable, but worded differently from the job text
  3 "decoy" CVs     - stuffed with the job's keywords but in the wrong role
This lets the demo show where keyword search, semantic search and reranking differ.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

LOCATIONS = ["London", "Manchester", "Birmingham", "Leeds", "Edinburgh", "Bristol"]
SENIORITY = ["Junior", "Mid", "Senior", "Lead"]
SECTORS = ["Finance", "Technology", "Retail", "Healthcare", "Energy"]
YEARS = {"Junior": (0, 2), "Mid": (3, 5), "Senior": (6, 10), "Lead": (8, 15)}

DOMAIN = {
    "Finance": ["payments", "card transaction", "risk", "lending", "trading"],
    "Technology": ["product usage", "subscription", "platform telemetry", "customer", "billing"],
    "Retail": ["sales", "stock", "loyalty", "supply chain", "store footfall"],
    "Healthcare": ["patient", "appointment", "clinical", "pharmacy", "referral"],
    "Energy": ["meter", "grid", "trading", "billing", "asset maintenance"],
}

ALL_SECTORS = list(SECTORS)

FAMILIES = {
    "data_engineer": {
        "titles": ["Data Engineer", "Analytics Engineer", "Big Data Engineer"],
        "sectors": ALL_SECTORS,
        "skills": ["Python", "SQL", "Spark", "Airflow", "dbt", "Kafka", "Snowflake", "Azure", "AWS", "Delta Lake", "Docker"],
        "bullets": [
            "Built and maintained {n} data pipelines moving {domain} data into a central analytics platform.",
            "Wrote Python and SQL transformations and added automated data quality checks.",
            "Orchestrated nightly and near-real-time loads and handled failures and backfills.",
            "Reduced pipeline run time by {pct}% through partitioning and job tuning.",
            "Worked with analysts to model {domain} data for reporting.",
            "Documented datasets and supported colleagues who consume them.",
        ],
    },
    "bi_developer": {
        "titles": ["BI Developer", "Reporting Analyst", "Data Analyst"],
        "sectors": ALL_SECTORS,
        "skills": ["SQL", "Excel", "Tableau", "Looker", "Qlik", "Data modelling", "KPI design", "SSRS", "Python"],
        "bullets": [
            "Produced {n} recurring reports and dashboards for {domain} stakeholders.",
            "Gathered requirements from managers and turned them into agreed KPIs.",
            "Wrote SQL to combine {domain} data from several source systems.",
            "Cut report refresh time by {pct}% by simplifying queries.",
            "Trained business users to explore data themselves.",
            "Validated numbers against finance and operations reports.",
        ],
    },
    "ml_engineer": {
        "titles": ["Machine Learning Engineer", "Data Scientist", "Applied Scientist"],
        "sectors": ALL_SECTORS,
        "skills": ["Python", "scikit-learn", "TensorFlow", "XGBoost", "MLflow", "SQL", "Docker", "Statistics", "Forecasting"],
        "bullets": [
            "Developed {n} predictive models for {domain} use cases and tracked their accuracy.",
            "Designed experiments and A/B tests to measure business impact.",
            "Packaged models as services and monitored them after release.",
            "Improved forecast accuracy by {pct}% with better features.",
            "Explained model results to non-technical stakeholders.",
            "Cleaned and prepared large {domain} datasets for training.",
        ],
    },
    "devops_engineer": {
        "titles": ["DevOps Engineer", "Platform Engineer", "Cloud Engineer"],
        "sectors": ALL_SECTORS,
        "skills": ["Linux", "Docker", "Jenkins", "Ansible", "AWS", "Azure", "Bash", "Python", "Prometheus", "Grafana"],
        "bullets": [
            "Maintained build and release automation for {n} services.",
            "Managed virtual machines, networks and storage for {domain} systems.",
            "Set up monitoring dashboards and alert rules.",
            "Reduced release time by {pct}% by automating manual steps.",
            "Handled incidents and wrote post-incident reviews.",
            "Hardened systems and kept them patched.",
        ],
    },
    "software_engineer": {
        "titles": ["Software Engineer", "Backend Developer", "Full Stack Developer"],
        "sectors": ALL_SECTORS,
        "skills": ["Java", "C#", "Python", "TypeScript", "React", "REST APIs", "PostgreSQL", "Git", "Unit testing"],
        "bullets": [
            "Developed {n} features for a {domain} application used daily by customers.",
            "Wrote unit and integration tests and reviewed colleagues' code.",
            "Designed REST APIs and database schemas.",
            "Improved page response times by {pct}%.",
            "Worked in an agile team with product owners and testers.",
            "Fixed production bugs and supported releases.",
        ],
    },
    "accountant": {
        "titles": ["Accountant", "Management Accountant", "Finance Analyst"],
        "sectors": ["Finance", "Retail", "Healthcare", "Energy", "Technology"],
        "skills": ["Excel", "SAP", "Xero", "Sage", "Budgeting", "Forecasting", "VAT", "Payroll", "ACCA", "CIMA"],
        "bullets": [
            "Prepared monthly management accounts for {n} cost centres.",
            "Produced budgets and forecasts for the {domain} division.",
            "Reconciled ledgers and investigated variances.",
            "Shortened the monthly reporting cycle by {pct}%.",
            "Supported the external audit and tax filings.",
            "Reviewed expense claims and supplier invoices.",
        ],
    },
    "sales_manager": {
        "titles": ["Sales Manager", "Account Executive", "Business Development Manager"],
        "sectors": ALL_SECTORS,
        "skills": ["Negotiation", "CRM", "Salesforce", "Pipeline management", "Presentations", "Forecasting"],
        "bullets": [
            "Managed a pipeline of {n} accounts in the {domain} space and exceeded targets.",
            "Ran product demonstrations and prepared proposals.",
            "Grew revenue by {pct}% year on year.",
            "Coached junior sales staff and ran weekly pipeline reviews.",
            "Built long-term relationships with senior customers.",
            "Worked with marketing on campaigns and events.",
        ],
    },
    "recruiter": {
        "titles": ["Recruitment Consultant", "Talent Acquisition Partner", "Resourcer"],
        "sectors": ALL_SECTORS,
        "skills": ["Sourcing", "LinkedIn Recruiter", "Interviewing", "Client management", "ATS", "Negotiation"],
        "bullets": [
            "Filled {n} roles for clients in the {domain} sector.",
            "Sourced candidates through job boards, networking and referrals.",
            "Screened applicants and prepared shortlists for hiring managers.",
            "Reduced time to hire by {pct}%.",
            "Negotiated offers and managed candidates through onboarding.",
            "Maintained the applicant tracking system.",
        ],
    },
    "project_manager": {
        "titles": ["Project Manager", "Programme Manager", "Delivery Manager"],
        "sectors": ALL_SECTORS,
        "skills": ["Prince2", "Agile", "Stakeholder management", "Risk management", "MS Project", "Budgeting", "Jira"],
        "bullets": [
            "Delivered {n} projects for the {domain} business, on time and on budget.",
            "Maintained plans, risk logs and status reports.",
            "Chaired steering groups and managed stakeholders.",
            "Brought a delayed programme back on track, saving {pct}% of budget.",
            "Coordinated suppliers and internal teams.",
            "Introduced agile ways of working.",
        ],
    },
}

# ----------------------------------------------------------------------------
# Planted test cases: five jobs, each with 3 relevant CVs and 3 keyword decoys.
# ----------------------------------------------------------------------------
PLANTED = [
    {
        "job": {
            "id": "J1",
            "title": "Senior Data Engineer (Payments)",
            "description": (
                "We are hiring a Senior Data Engineer to build PySpark pipelines on Databricks and "
                "Azure Data Factory for a bank's payments data platform. You will design ingestion from "
                "card and transaction feeds, model data in Delta Lake, and own data quality, monitoring "
                "and cost. Strong Python and SQL, with experience of regulated financial data."
            ),
            "filters": {"location": ["London"], "seniority": ["Senior", "Lead"], "sector": ["Finance"]},
        },
        "common": {"location": "London", "sector": "Finance"},
        "relevant": [
            {"title": "Senior Data Engineer", "seniority": "Senior", "years": 8,
             "skills": ["Python", "Spark", "SQL", "Azure"],
             "text": "Senior engineer who designed the lakehouse behind a retail bank's card transaction reporting. Wrote Spark jobs in Python for nightly and streaming loads, orchestrated through Azure's data integration service, with reconciliation checks and alerting for late or bad records. Reduced cluster spend by tuning job sizing."},
            {"title": "Lead Data Platform Engineer", "seniority": "Lead", "years": 11,
             "skills": ["Python", "Spark", "SQL", "Delta Lake"],
             "text": "Led a small team moving payments and settlement data from a legacy warehouse into a cloud analytics platform. Built distributed ETL in Spark, versioned tables for audit and time travel, and automated data validation to meet regulatory reporting deadlines."},
            {"title": "Senior Analytics Engineer", "seniority": "Senior", "years": 7,
             "skills": ["Python", "SQL", "Azure", "ADF"],
             "text": "Built ingestion for card-scheme and SWIFT files into a central data platform on Azure. Python, SQL and notebook-based Spark processing, scheduled with ADF. Owned data quality dashboards and incident response for finance stakeholders."},
        ],
        "decoys": [
            {"title": "Technical Recruiter", "seniority": "Senior", "years": 9,
             "skills": ["Sourcing", "Interviewing"],
             "text": "Technical recruiter placing candidates into banking technology roles. Familiar with the vocabulary of the field: PySpark, Databricks, Azure Data Factory, Delta Lake, Python, SQL, payments data platform. Does not write code; focuses on sourcing, interviews and offers for engineering teams."},
            {"title": "Sales Manager", "seniority": "Senior", "years": 10,
             "skills": ["Negotiation", "CRM"],
             "text": "Sales manager for a software vendor selling Databricks and Azure Data Factory licences to banks. Talks daily about PySpark pipelines, Delta Lake and payments data platforms with customers' engineers. Consistently hits quota; no hands-on engineering experience."},
            {"title": "Programme Manager", "seniority": "Lead", "years": 12,
             "skills": ["Prince2", "Risk management"],
             "text": "Programme manager for finance transformation. Coordinated teams delivering PySpark and Databricks pipelines, Azure Data Factory migrations and payments data platform work. Owns plans, risks and budgets, not the technical build."},
        ],
    },
    {
        "job": {
            "id": "J2",
            "title": "Business Intelligence Developer (Retail)",
            "description": (
                "Business Intelligence Developer to build Power BI dashboards and DAX measures on a "
                "star-schema model for retail trading and finance teams. Work with stakeholders to define "
                "KPIs, optimise report performance and manage refresh schedules. SQL and data modelling "
                "are essential."
            ),
            "filters": {"location": ["Manchester"], "seniority": ["Mid", "Senior"], "sector": ["Retail"]},
        },
        "common": {"location": "Manchester", "sector": "Retail"},
        "relevant": [
            {"title": "BI Developer", "seniority": "Mid", "years": 5,
             "skills": ["SQL", "Power BI", "Data modelling"],
             "text": "Built interactive management reporting for store operations, including a dimensional model of sales and stock, calculated measures for margin and sell-through, and scheduled refreshes. Worked with trading managers to agree the KPIs."},
            {"title": "Self-Service Analytics Developer", "seniority": "Senior", "years": 7,
             "skills": ["SQL Server", "Dashboards"],
             "text": "Self-service analytics developer for a high-street retailer: designed fact and dimension tables in SQL Server, created executive dashboards in a Microsoft reporting tool, tuned slow reports and trained analysts to build their own views."},
            {"title": "Reporting Analyst", "seniority": "Mid", "years": 4,
             "skills": ["SQL", "DAX"],
             "text": "Reporting analyst turned BI developer. Delivered weekly trading packs, KPI scorecards and drill-through reports for buyers; wrote complex SQL and DAX, and cut dashboard load time from minutes to seconds."},
        ],
        "decoys": [
            {"title": "Store Manager", "seniority": "Senior", "years": 9,
             "skills": ["Staffing", "Stock control"],
             "text": "Retail store manager. Reads Power BI dashboards each morning, understands DAX measures and star-schema reports only as a consumer, and asks analysts for new KPIs. Experienced in staffing, stock and customer service."},
            {"title": "Marketing Executive", "seniority": "Mid", "years": 4,
             "skills": ["Social media", "Events"],
             "text": "Marketing executive who used Power BI, DAX, star schema, SQL, KPIs and dashboard buzzwords in presentations to describe campaigns. Responsible for social media content and events, with no development background."},
            {"title": "Recruitment Consultant", "seniority": "Mid", "years": 5,
             "skills": ["Sourcing", "Client management"],
             "text": "Recruitment consultant specialising in business intelligence developer vacancies in retail. Knows Power BI, DAX, SQL, data modelling and KPI terminology from briefing calls; builds candidate shortlists and manages client relationships."},
        ],
    },
    {
        "job": {
            "id": "J3",
            "title": "Senior Machine Learning Engineer (Search)",
            "description": (
                "Senior Machine Learning Engineer to productionise NLP models for document search and "
                "ranking. You will build training and evaluation pipelines in Python and PyTorch, deploy "
                "models as services on Kubernetes, and monitor drift and latency. Experience with "
                "embeddings and retrieval is a plus."
            ),
            "filters": {"location": ["Edinburgh"], "seniority": ["Senior", "Lead"], "sector": ["Technology"]},
        },
        "common": {"location": "Edinburgh", "sector": "Technology"},
        "relevant": [
            {"title": "Senior Machine Learning Engineer", "seniority": "Senior", "years": 8,
             "skills": ["Python", "PyTorch", "Docker"],
             "text": "Took language models from notebook to production for a document retrieval product: fine-tuned transformer encoders, built offline evaluation sets, served models through containerised APIs on a cluster and tracked latency and quality regressions."},
            {"title": "Lead Applied Scientist", "seniority": "Lead", "years": 10,
             "skills": ["Python", "Experimentation"],
             "text": "Applied scientist focused on semantic search: trained text embedding and ranking models, ran A/B tests on relevance, and shipped vector-based retrieval services. Wrote Python tooling for reproducible experiments."},
            {"title": "Machine Learning Engineer", "seniority": "Senior", "years": 6,
             "skills": ["Python", "MLOps"],
             "text": "Engineer on a team deploying deep learning models for text classification and entity extraction. Automated retraining, model registry and canary releases; built dashboards for data drift and response times."},
        ],
        "decoys": [
            {"title": "Product Manager", "seniority": "Senior", "years": 8,
             "skills": ["Roadmaps", "Stakeholders"],
             "text": "Product manager for an AI search start-up. Writes roadmaps mentioning NLP, PyTorch, embeddings, retrieval, Kubernetes and drift monitoring. Coordinates engineers and customers; has not trained or deployed models personally."},
            {"title": "Technology Journalist", "seniority": "Senior", "years": 9,
             "skills": ["Writing", "Interviewing"],
             "text": "Journalist who completed machine learning courses. Keywords: Python, PyTorch, NLP, embeddings, Kubernetes, ranking. Writes articles on technology trends and interviews engineers; no production engineering experience."},
            {"title": "Sales Engineer", "seniority": "Senior", "years": 7,
             "skills": ["Demos", "Presales"],
             "text": "Senior sales engineer demonstrating a vendor's NLP and vector search platform. Fluent in the vocabulary of PyTorch, embeddings, Kubernetes and ranking from customer demos; scripts demos but does not build or maintain production systems."},
        ],
    },
    {
        "job": {
            "id": "J4",
            "title": "Cloud Platform Engineer",
            "description": (
                "Cloud Platform Engineer to run Kubernetes clusters on Azure, write Terraform modules, "
                "and build CI/CD pipelines in Azure DevOps. You will improve reliability with monitoring "
                "and on-call, and support developers with self-service deployment."
            ),
            "filters": {"location": ["Bristol"], "seniority": ["Mid", "Senior"], "sector": ["Technology"]},
        },
        "common": {"location": "Bristol", "sector": "Technology"},
        "relevant": [
            {"title": "Platform Engineer", "seniority": "Mid", "years": 5,
             "skills": ["Azure", "k8s", "CI/CD"],
             "text": "Operated container platforms for a SaaS product: managed k8s clusters in Azure, provisioned networks and databases as code, and built release pipelines with automated tests and approvals. Improved uptime through alerting and runbooks."},
            {"title": "Infrastructure Engineer", "seniority": "Senior", "years": 7,
             "skills": ["GitOps", "Cloud"],
             "text": "Infrastructure engineer automating cloud environments with declarative templates, GitOps deployments and pipeline-as-code. Joined the on-call rota and cut deployment time from days to minutes."},
            {"title": "Site Reliability Engineer", "seniority": "Senior", "years": 8,
             "skills": ["Observability", "SLOs"],
             "text": "Site reliability engineer: built the observability stack, defined service level objectives, managed autoscaling clusters and wrote reusable infrastructure modules. Mentored developers on deploying services safely."},
        ],
        "decoys": [
            {"title": "IT Support Analyst", "seniority": "Mid", "years": 4,
             "skills": ["Helpdesk", "Windows"],
             "text": "IT support analyst who has read about Kubernetes, Terraform, Azure DevOps, CI/CD, monitoring and on-call practices while studying for certifications. Day to day resets passwords and manages laptops."},
            {"title": "Cloud Sales Specialist", "seniority": "Senior", "years": 8,
             "skills": ["Negotiation", "Pipeline management"],
             "text": "Cloud sales specialist selling Azure Kubernetes, Terraform Enterprise licences and CI/CD tooling to mid-size firms. Knows the product names and benefits; no engineering responsibilities."},
            {"title": "Scrum Master", "seniority": "Mid", "years": 5,
             "skills": ["Agile", "Jira"],
             "text": "Scrum master supporting a platform team that uses Kubernetes, Terraform and Azure DevOps pipelines. Runs ceremonies and tracks tickets, including on-call rota planning."},
        ],
    },
    {
        "job": {
            "id": "J5",
            "title": "Financial Accountant",
            "description": (
                "Financial Accountant for month-end close, balance sheet reconciliations and statutory "
                "reporting under IFRS. Prepare journals, accruals and management accounts, support the "
                "annual audit and improve close processes. ACA, ACCA or CIMA qualified or part-qualified."
            ),
            "filters": {"location": ["Leeds"], "seniority": ["Mid", "Senior"], "sector": ["Finance"]},
        },
        "common": {"location": "Leeds", "sector": "Finance"},
        "relevant": [
            {"title": "Financial Accountant", "seniority": "Mid", "years": 5,
             "skills": ["ACCA", "Excel"],
             "text": "Part-qualified ACCA accountant running month-end for a regional group: posted accruals and prepayments, reconciled bank and intercompany balances, and produced management accounts with variance commentary. Supported external audit queries."},
            {"title": "Group Accountant", "seniority": "Senior", "years": 8,
             "skills": ["Consolidation", "VAT"],
             "text": "Finance professional preparing statutory accounts and consolidation schedules; owned the fixed asset register, VAT returns and balance sheet reviews, and shortened the close calendar by two days."},
            {"title": "Assistant Financial Controller", "seniority": "Senior", "years": 9,
             "skills": ["IFRS 16", "Audit"],
             "text": "Assistant financial controller. Prepared journals, bank reconciliations, lease accounting entries under IFRS 16 and year-end audit working papers; coordinated with auditors and the planning team."},
        ],
        "decoys": [
            {"title": "Software Engineer", "seniority": "Senior", "years": 8,
             "skills": ["C#", "SQL"],
             "text": "Software engineer building accounting software. Implements month-end close workflows, reconciliation matching, IFRS reporting modules and journal posting features in code; not a qualified accountant and has never prepared accounts."},
            {"title": "Recruitment Consultant", "seniority": "Mid", "years": 5,
             "skills": ["Sourcing", "Client management"],
             "text": "Recruitment consultant placing financial accountants. Knows month-end close, reconciliations, IFRS, ACCA and CIMA terms from client briefs; screens candidates but is not an accountant."},
            {"title": "Operations Analyst", "seniority": "Mid", "years": 4,
             "skills": ["Purchase orders", "Excel"],
             "text": "Operations analyst who handles purchase orders and invoices; occasionally helps with month-end close tasks and reconciliations by sending spreadsheets to the finance team. Interested in studying for ACCA in future."},
        ],
    },
]


def _planted_docs():
    """Expand PLANTED into CV documents and the jobs.json structure."""
    docs, jobs = [], []
    for case in PLANTED:
        job = dict(case["job"])
        rel_ids, dec_ids = [], []
        for kind, items, prefix in (("relevant", case["relevant"], "R"), ("decoys", case["decoys"], "D")):
            for i, item in enumerate(items, start=1):
                cid = f"P-{job['id']}-{prefix}{i}"
                (rel_ids if kind == "relevant" else dec_ids).append(cid)
                docs.append({
                    "candidate_id": cid,
                    "name": f"Candidate {cid}",
                    "title": item["title"],
                    "location": case["common"]["location"],
                    "seniority": item["seniority"],
                    "sector": case["common"]["sector"],
                    "years_experience": item["years"],
                    "skills": item["skills"],
                    "cv_text": f"{item['title']}. {item['text']}",
                })
        job["relevant_ids"] = rel_ids
        job["decoy_ids"] = dec_ids
        jobs.append(job)
    return docs, jobs


def _random_cv(rng: random.Random, idx: int) -> dict:
    fam = FAMILIES[rng.choice(list(FAMILIES))]
    sector = rng.choice(fam["sectors"])
    seniority = rng.choices(SENIORITY, weights=[2, 4, 3, 1])[0]
    lo, hi = YEARS[seniority]
    years = rng.randint(lo, hi)
    base_title = rng.choice(fam["titles"])
    title = base_title if seniority == "Mid" else f"{seniority} {base_title}"
    location = rng.choice(LOCATIONS)
    domain = rng.choice(DOMAIN[sector])
    bullets = [
        b.format(n=rng.randint(3, 40), pct=rng.randint(10, 60), domain=domain)
        for b in rng.sample(fam["bullets"], k=4)
    ]
    skills = rng.sample(fam["skills"], k=min(7, len(fam["skills"])))
    text = (
        f"{title} with {years} years of experience in {sector.lower()}, based in {location}. "
        + " ".join(bullets)
        + f" Skills: {', '.join(skills)}."
    )
    if rng.random() < 0.08:  # a little lexical noise from other fields
        other = FAMILIES[rng.choice(list(FAMILIES))]
        text += f" Recently attended a talk on {rng.choice(other['skills'])}."
    cid = f"C{idx:06d}"
    return {
        "candidate_id": cid,
        "name": f"Candidate {cid}",
        "title": title,
        "location": location,
        "seniority": seniority,
        "sector": sector,
        "years_experience": years,
        "skills": skills,
        "cv_text": text,
    }


def generate(count: int = 5000, seed: int = 42):
    """Return (cv_docs, jobs). cv_docs contains `count` random CVs plus the planted ones."""
    rng = random.Random(seed)
    docs = [_random_cv(rng, i) for i in range(1, count + 1)]
    planted_docs, jobs = _planted_docs()
    docs.extend(planted_docs)
    rng.shuffle(docs)
    return docs, jobs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--count", type=int, default=5000, help="number of random CVs (default 5000)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", default="data")
    args = parser.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    docs, jobs = generate(args.count, args.seed)
    with (out / "cvs.jsonl").open("w", encoding="utf-8") as fh:
        for d in docs:
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    (out / "jobs.json").write_text(json.dumps(jobs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(docs)} CVs to {out / 'cvs.jsonl'} and {len(jobs)} jobs to {out / 'jobs.json'}")


if __name__ == "__main__":
    main()
