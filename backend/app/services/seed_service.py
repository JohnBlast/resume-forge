"""Seed service — load artificial bullet bank, skills, and preset resume for testing."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.profile import UserProfileCreate
from app.schemas.bullet_bank import BulletBankEntryCreate
from app.schemas.skills_bank import SkillsBankEntryCreate
from app.schemas.application import ApplicationCreate, ApplicationUpdate, VersionSaveRequest, SelectedBulletSaveItem
from app.services.profile_service import get_profile, create_profile, update_profile
from app.services.bullet_bank_service import get_bullets, create_bullet
from app.services.skills_bank_service import get_skills, create_skill
from app.services.few_shot_service import get_examples, create_example, delete_example
from app.services.application_service import list_applications, get_application, create_application, update_application
from app.services.version_service import list_versions, manual_save


# Jordan M. Ellison fictional PM persona
PROFILE_DATA = {
    "full_name": "Jordan M. Ellison",
    "location": "Port Merritt, OR",
    "target_titles": [
        "Senior Product Manager",
        "Principal Product Manager",
        "Group Product Manager",
    ],
    "target_industries": [
        "Enterprise SaaS",
        "Financial technology",
        "Healthcare technology",
    ],
    "seniority_level": "Senior IC / emerging people leadership",
    "employment_type": "Full-time",
    "emphasis_skills": [
        "AI/ML platform product strategy",
        "Cross-functional delivery at scale",
        "Metrics, experimentation, and monetization",
        "Regulatory-aware roadmap design",
    ],
    "preferred_tone": "Direct, confident, outcome-led; concise bullets with measurable impact",
    "max_bullets_per_role": 5,
    "min_bullets_per_role": 3,
}

BULLETS_DATA = [
    ("Nimbus Ledger Systems", "Associate Product Manager", "Jan 2016", "Jun 2018", True,
     "Shipped a merchant onboarding checklist that cut time-to-first-transaction from 11 days to 4 days across 120 pilot accounts, measured via funnel analytics in Mixpanel."),
    ("Nimbus Ledger Systems", "Associate Product Manager", "Jan 2016", "Jun 2018", True,
     "Partnered with risk and compliance to define acceptance criteria for KYC document checks, reducing manual review tickets by 28% in a 10-week rollout."),
    ("Harborline Freight Analytics", "Product Manager, Co-founder", "Jul 2018", "Mar 2020", True,
     "Built an MVP route-optimization dashboard for mid-market carriers; secured 3 design partners and reached $180K ARR within 14 months with a team of 4 engineers."),
    ("Harborline Freight Analytics", "Product Manager, Co-founder", "Jul 2018", "Mar 2020", True,
     "Defined pricing and packaging for tiered API access, lifting average contract value by 19% without increasing churn in quarterly cohort reviews."),
    ("Cedarwell Health Interfaces", "Product Manager", "Apr 2020", "Aug 2022", False,
     "Led a clinician workflow initiative for EHR-adjacent task routing; cut duplicate documentation events by 37% in usability tests with 24 providers across two sites."),
    ("Cedarwell Health Interfaces", "Product Manager", "Apr 2020", "Aug 2022", False,
     "Negotiated roadmap tradeoffs with clinical ops and legal to ship audit-ready activity logs ahead of a regional compliance review window, avoiding a projected 6-week launch slip."),
    ("Cedarwell Health Interfaces", "Product Manager", "Apr 2020", "Aug 2022", False,
     "Instituted quarterly OKRs tied to activation metrics, aligning 3 product pods and improving feature adoption velocity by 22% quarter-over-quarter in the core scheduling module."),
    ("Veltrix Cloud Commerce", "Senior Product Manager", "Sep 2022", "Present", False,
     "Owned the B2B subscription billing platform roadmap for accounts up to $50M ARR; reduced involuntary churn attributed to payment retries by 14% through dunning experiments."),
    ("Veltrix Cloud Commerce", "Senior Product Manager", "Sep 2022", "Present", False,
     "Directed a cross-functional team of 8 (PM, design, 5 engineers, analyst) to launch usage-based metering, unlocking $3.2M incremental ARR in the first two fiscal quarters post-launch."),
    ("Veltrix Cloud Commerce", "Senior Product Manager", "Sep 2022", "Present", False,
     "Introduced a lightweight PRD template and review cadence that cut time from idea intake to engineering kickoff by 18 days on average across 6 squads."),
    ("Veltrix Cloud Commerce", "Senior Product Manager", "Sep 2022", "Present", False,
     "Partnered with applied science to ship an internal recommendation service for upsell prompts, improving qualified pipeline creation by 9% in A/B tests with 1.4M monthly active seats."),
    ("Quoridium Platform Labs", "Senior Product Manager, AI Platform", "Jan 2024", "Present", False,
     "Defined the internal MLOps evaluation toolkit for model promotion gates, reducing production incidents tied to regressions by 31% over two release trains."),
    ("Quoridium Platform Labs", "Senior Product Manager, AI Platform", "Jan 2024", "Present", False,
     "Rolled out a feature-flagged embeddings API to 11 product teams, holding p95 latency flat at 240ms while increasing monthly inference volume by 4.7x."),
    ("Quoridium Platform Labs", "Senior Product Manager, AI Platform", "Jan 2024", "Present", False,
     "Built a stakeholder council with security and privacy to publish model cards and data lineage requirements, unblocking enterprise procurement for three $1M+ deals."),
]

SKILLS_DATA = {
    "Leadership & Strategy": [
        "Roadmapping under uncertainty",
        "Stakeholder alignment and executive communication",
        "Pricing and packaging strategy",
        "Cross-functional prioritization",
        "Hiring and mentoring associate PMs",
    ],
    "Technical & AI": [
        "ML product lifecycle and evaluation metrics",
        "API design and developer experience",
        "Data pipelines and experimentation design",
        "System reliability and SLO thinking",
        "Privacy-by-design for customer data products",
    ],
    "Tools": [
        "Jira / Linear",
        "Figma",
        "SQL (Snowflake, BigQuery)",
        "Amplitude / Mixpanel",
        "GitHub / CI visibility",
        "Notion / Confluence",
    ],
}

FEW_SHOT_DATA = [
    {"weak_bullet": "Worked on improving the onboarding flow for new users.",
     "strong_bullet": "Redesigned self-serve onboarding and reduced median time-to-first-success from 18 minutes to 6 minutes (+62% completion), validated with a 6-week A/B test across 40K signups."},
    {"weak_bullet": "Responsible for running experiments to see what customers liked.",
     "strong_bullet": "Prioritized a testing backlog tied to revenue: shipped 9 experiments in two quarters, yielding a +3.4% lift in paid conversion and a projected $1.1M ARR impact."},
    {"weak_bullet": "The analytics dashboard was updated based on feedback from sales.",
     "strong_bullet": "Partnered with sales ops to rebuild pipeline health dashboards; cut weekly forecast prep from 6 hours to 45 minutes for 35 reps and improved forecast accuracy by 12 points."},
    {"weak_bullet": "Helped build a platform used by internal teams for their projects.",
     "strong_bullet": "Launched an internal feature store with standardized feature definitions and access controls, enabling 8 product teams to ship model-backed features 3x faster with fewer data disputes."},
    {"weak_bullet": "Led a project that went well and stakeholders were happy.",
     "strong_bullet": "Situation: enterprise deals stalled on security review. Task: define minimum viable audit artifacts. Action: shipped automated access logs + export workflow in 8 weeks. Result: unblocked $4.5M ARR in pipeline and cut review cycle time from 26 days to 9 days."},
]

SAMPLE_JD = """Aurora Meridian Software builds workflow automation for regulated industries. We are hiring a
Senior Product Manager to own our AI Platform: the services, tooling, and guardrails that let
product teams ship machine-learning features safely and quickly.

You will define multi-quarter roadmaps across model lifecycle workflows, evaluation, monitoring,
and developer-facing APIs. You will partner closely with applied science, platform engineering,
security, and GTM to translate customer pain into crisp requirements, success metrics, and phased
delivery plans. We expect strong written communication, ruthless prioritization, and comfort
operating in ambiguous technical domains.

Requirements: 6+ years in product management with 2+ years on platform or infrastructure-adjacent
products; experience shipping APIs or internal developer products; demonstrated ability to drive
metrics via experimentation; experience collaborating with ML/AI stakeholders; excellent
stakeholder management.

Nice-to-haves: experience in highly regulated environments; familiarity with embeddings/RAG
patterns; background in billing/usage metering; experience defining responsible AI controls
(evaluations, red teaming workflows, audit trails)."""

PRE_GENERATED_SELECTED = [
    ("Quoridium Platform Labs", "Senior Product Manager, AI Platform",
     "Defined the internal MLOps evaluation toolkit",
     "Defined the internal MLOps evaluation toolkit for model promotion gates, reducing production incidents tied to regressions by 31% over two release trains. Delivered guardrails for model lifecycle and evaluation workflows."),
    ("Quoridium Platform Labs", "Senior Product Manager, AI Platform",
     "Rolled out a feature-flagged embeddings API",
     "Rolled out a feature-flagged embeddings API to 11 product teams, holding p95 latency flat at 240ms while increasing monthly inference volume by 4.7x. Enabled developer teams to ship ML-backed features safely."),
    ("Quoridium Platform Labs", "Senior Product Manager, AI Platform",
     "Built a stakeholder council with security",
     "Built a stakeholder council with security and privacy to publish model cards and data lineage requirements, unblocking enterprise procurement for three $1M+ deals. Established responsible AI controls and audit trails."),
    ("Veltrix Cloud Commerce", "Senior Product Manager",
     "Directed a cross-functional team of 8",
     "Directed a cross-functional team of 8 (PM, design, 5 engineers, analyst) to launch usage-based metering, unlocking $3.2M incremental ARR in the first two fiscal quarters post-launch. Drove metrics and experimentation at scale."),
    ("Veltrix Cloud Commerce", "Senior Product Manager",
     "Partnered with applied science to ship",
     "Partnered with applied science to ship an internal recommendation service for upsell prompts, improving qualified pipeline creation by 9% in A/B tests with 1.4M monthly active seats. Demonstrated ML/AI stakeholder collaboration."),
    ("Cedarwell Health Interfaces", "Product Manager",
     "Negotiated roadmap tradeoffs with clinical ops",
     "Negotiated roadmap tradeoffs with clinical ops and legal to ship audit-ready activity logs ahead of a regional compliance review window, avoiding a projected 6-week launch slip. Experience in highly regulated environments."),
]

PRE_GENERATED_SUMMARY = (
    "Senior Product Manager with 8+ years driving AI platform strategy, ML lifecycle tooling, "
    "and developer-facing APIs. Track record shipping MLOps evaluation frameworks, embeddings APIs, "
    "and usage-based metering across enterprise SaaS. Combines cross-functional delivery at scale "
    "with regulatory-aware roadmap design for regulated industries."
)

# E2E scenarios dataset (John Herrera, 12 bullets)
E2E_PROFILE_DATA = {
    "full_name": "John Herrera",
    "location": "London, UK",
    "target_titles": ["Senior Product Manager", "Product Lead"],
    "target_industries": ["FinTech", "AI", "Enterprise SaaS"],
    "seniority_level": "Leadership",
    "employment_type": "Full-time",
    "emphasis_skills": ["AI/ML product development", "Platform strategy", "Regulated markets"],
    "exclusions": [],
    "preferred_tone": "Confident & direct",
    "max_bullets_per_role": 5,
}

E2E_BULLETS_DATA = [
    ("Behavox", "Product Manager 3 (Senior)", "June 2025", "January 2026", False,
     "Launched Mosaic Scout, an LLM-powered data discovery interface enabling front-office users to generate reports, charts, and tables via natural language. Secured CEO sponsorship and drove migration of 4 of 8 global banking clients to the NextGen platform."),
    ("Behavox", "Product Manager 3 (Senior)", "June 2025", "January 2026", False,
     "Architected and deployed Mosaic's AI-ready data model, partnering with Quants, Engineering, and Tier 1-2 banking customers to enable ML pipelines and feature engineering at scale. Integrated Bloomberg and Reuters market data, reducing feature-related client requests by ~70%."),
    ("Behavox", "Product Manager 3 (Senior)", "June 2025", "January 2026", False,
     "Built and launched an ML-powered Bond Recommender using transaction and inquiry data, embedding recommendations across platform touchpoints. Increased sales hit rate by 10–15%, helping Tier 1-2 banking customers capture £15M in additional wallet share."),
    ("Transport Exchange Group", "Product Manager", "Oct 2022", "June 2025", False,
     "Pioneered the first KYC/KYB and automated compliance system in the UK's road-based logistics industry, achieving a 99% verification rate among 8,500+ active members."),
    ("Transport Exchange Group", "Product Manager", "Oct 2022", "June 2025", False,
     "Led the Data team to release DaaP, generating £1M in revenue within H2 2023 and exceeding the annual revenue target. Collaborated with Sales and Marketing to identify new verticals."),
    ("Transport Exchange Group", "Product Manager", "Oct 2022", "June 2025", False,
     "Managed a cross-functional product and data team, fostering an inclusive culture. Mentored a Business Analyst and Data Analyst to transition into Product Owner roles."),
    ("Modulr Finance", "Associate Product Manager", "Oct 2021", "2022", False,
     "Designed and implemented a BACS fund reservation system in collaboration with a credit bureau, enabling financing companies to disburse loans. Generated £200K in monthly revenue."),
    ("TransUnion", "Product Manager", "Sept 2019", "Dec 2020", False,
     "Secured approval from four major banks for proof of concepts and pilots, resulting in closed deals."),
    ("RealTair Inc", "Product Manager", "2017", "2019", True,
     "Led Agile transformation across 4 real estate tech products, shipping features in 2-week sprints."),
    ("Omnibus Tech", "Co-founder", "2016", "2017", True,
     "Built and commercialized MVP ERP for legal firms; raised $10K seed, generated $20K revenue."),
    ("Behavox", "Product Manager 3 (Senior)", "June 2025", "January 2026", False,
     "Delivered AI-powered self-service ETL with intelligent data mapping and natural language configuration. Reduced data change requests by ~50%, support tickets by ~80%."),
    ("Behavox", "Product Manager 3 (Senior)", "June 2025", "January 2026", False,
     "Led executive workshops and enterprise sales cycles, partnering with Managing Directors and Sales Leads to drive AI platform adoption across regulated banking environments."),
]

E2E_SKILLS_DATA = {
    "Product Leadership & Strategy": ["Platform strategy", "Roadmapping", "Stakeholder management", "Go-to-market strategy", "Regulated markets"],
    "AI/ML & Technical Execution": ["LLM interfaces", "Recommender systems", "ML pipelines", "NLP", "API design"],
    "Toolkit": ["JIRA", "Figma", "Tableau", "Claude", "Cursor"],
}

E2E_FEW_SHOT = [
    {"weak_bullet": "Worked on improving the onboarding flow for new users.",
     "strong_bullet": "Redesigned self-serve onboarding and reduced median time-to-first-success from 18 minutes to 6 minutes (+62% completion), validated with a 6-week A/B test across 40K signups."},
    {"weak_bullet": "Responsible for running experiments to see what customers liked.",
     "strong_bullet": "Prioritized a testing backlog tied to revenue: shipped 9 experiments in two quarters, yielding a +3.4% lift in paid conversion and a projected $1.1M ARR impact."},
    {"weak_bullet": "The analytics dashboard was updated based on feedback from sales.",
     "strong_bullet": "Partnered with sales ops to rebuild pipeline health dashboards; cut weekly forecast prep from 6 hours to 45 minutes for 35 reps and improved forecast accuracy by 12 points."},
]

E2E_SAMPLE_JD = """Senior Product Manager — AI Platform

We're looking for a Senior Product Manager to lead our AI platform team. You'll define the strategy and roadmap for our ML infrastructure, working closely with engineering and data science to ship products that drive measurable business outcomes.

Requirements:
- 5+ years of product management experience
- Direct experience building AI/ML-powered products
- Track record of shipping products in regulated industries (financial services preferred)
- Experience working with LLMs and NLP technologies
- Stakeholder management across engineering, data science, and business teams"""


PRE_GENERATED_COMPETENCIES = [
    {"category": "Leadership & Strategy", "skills": ["Roadmapping under uncertainty", "Stakeholder alignment and executive communication", "Cross-functional prioritization"], "omitted": False},
    {"category": "Technical & AI", "skills": ["ML product lifecycle and evaluation metrics", "API design and developer experience", "Data pipelines and experimentation design", "System reliability and SLO thinking"], "omitted": False},
    {"category": "Tools", "skills": ["Jira / Linear", "SQL (Snowflake, BigQuery)", "Amplitude / Mixpanel", "GitHub / CI visibility"], "omitted": False},
]


async def reset_and_seed(db: AsyncSession) -> dict:
    """
    Delete all data (profile and cascaded records) and load demo profile with bullets, skills, sample app.
    Use when profile creation is stuck or user needs a fresh start.
    """
    profile = await get_profile(db)
    if profile:
        db.delete(profile)
        await db.flush()
    return await seed_test_data(db)


async def seed_test_data(db: AsyncSession) -> dict:
    """
    Load artificial bullet bank, skills, few-shot examples, and a preset resume.
    Idempotent: skips items that already exist.
    Returns summary of what was created.
    """
    summary = {
        "profile_created": False,
        "bullets_added": 0,
        "skills_added": 0,
        "few_shot_replaced": True,
        "application_created": False,
        "application_id": None,
        "preset_resume_created": False,
    }

    # Profile (only create if missing; do not overwrite existing)
    profile = await get_profile(db)
    if not profile:
        await create_profile(db, UserProfileCreate(**PROFILE_DATA))
        summary["profile_created"] = True

    # Bullets
    bullets = await get_bullets(db)
    if len(bullets) == 0:
        for company, title, start, end, early, text in BULLETS_DATA:
            await create_bullet(db, BulletBankEntryCreate(
                company=company,
                job_title=title,
                date_range_start=start,
                date_range_end=end,
                early_career=early,
                bullet_text=text,
            ))
            summary["bullets_added"] += 1
    bullets = await get_bullets(db)

    # Skills
    skills = await get_skills(db)
    if len(skills) == 0:
        for category, skill_list in SKILLS_DATA.items():
            for skill_name in skill_list:
                await create_skill(db, SkillsBankEntryCreate(skill_name=skill_name, category=category))
                summary["skills_added"] += 1

    # Few-shot: replace with defaults
    examples = await get_examples(db)
    for ex in examples:
        await delete_example(db, ex.example_id)
    for pair in FEW_SHOT_DATA:
        await create_example(db, pair["weak_bullet"], pair["strong_bullet"])

    # Application
    apps = await list_applications(db, include_archived=True)
    aurora = next((a for a in apps if a.company_name == "Aurora Meridian Software"), None)
    if not aurora:
        aurora = await create_application(db, ApplicationCreate(
            company_name="Aurora Meridian Software",
            role_title="Senior Product Manager - AI Platform",
        ))
        await update_application(db, aurora.application_id, ApplicationUpdate(jd_text=SAMPLE_JD))
        summary["application_created"] = True
    summary["application_id"] = aurora.application_id

    # Preset resume (version)
    versions = await list_versions(db, aurora.application_id)
    if len(versions) == 0:
        selected_bullets = []
        for company, title, text_start, rewritten in PRE_GENERATED_SELECTED:
            match = next(
                (b for b in bullets
                 if b.company == company and b.job_title == title
                 and (b.bullet_text.startswith(text_start[:35]) or text_start[:30] in b.bullet_text)),
                None,
            )
            if match:
                dr = f"{match.date_range_start or ''} – {match.date_range_end or ''}".strip(" –") or None
                selected_bullets.append(SelectedBulletSaveItem(
                    source_bullet_id=match.bullet_id,
                    role_company=company,
                    role_title=title,
                    date_range=dr,
                    original_text=match.bullet_text,
                    rewritten_text=rewritten,
                    display_mode="expanded",
                    relevance_score=85,
                    sort_order=len(selected_bullets),
                ))
        await manual_save(db, aurora.application_id, VersionSaveRequest(
            summary_text=PRE_GENERATED_SUMMARY,
            selected_bullets=selected_bullets,
            competencies=PRE_GENERATED_COMPETENCIES,
        ))
        summary["preset_resume_created"] = True

    return summary


async def seed_e2e_data(db: AsyncSession) -> dict:
    """
    Load e2e-scenarios dataset (John Herrera, 12 bullets, PM/AI focus).
    Idempotent: skips items that already exist.
    """
    summary = {
        "profile_created": False,
        "bullets_added": 0,
        "skills_added": 0,
        "few_shot_replaced": True,
        "application_created": False,
        "application_id": None,
    }
    profile = await get_profile(db)
    if not profile:
        await create_profile(db, UserProfileCreate(**E2E_PROFILE_DATA))
        summary["profile_created"] = True

    bullets = await get_bullets(db)
    if len(bullets) == 0:
        for company, title, start, end, early, text in E2E_BULLETS_DATA:
            await create_bullet(db, BulletBankEntryCreate(
                company=company,
                job_title=title,
                date_range_start=start,
                date_range_end=end,
                early_career=early,
                bullet_text=text,
            ))
            summary["bullets_added"] += 1

    skills = await get_skills(db)
    if len(skills) == 0:
        for category, skill_list in E2E_SKILLS_DATA.items():
            for skill_name in skill_list:
                await create_skill(db, SkillsBankEntryCreate(skill_name=skill_name, category=category))
                summary["skills_added"] += 1

    examples = await get_examples(db)
    for ex in examples:
        await delete_example(db, ex.example_id)
    for pair in E2E_FEW_SHOT:
        await create_example(db, pair["weak_bullet"], pair["strong_bullet"])

    apps = await list_applications(db, include_archived=True)
    sample = next((a for a in apps if a.company_name == "E2E Sample Co" and "AI Platform" in (a.role_title or "")), None)
    if not sample:
        sample = await create_application(db, ApplicationCreate(
            company_name="E2E Sample Co",
            role_title="Senior Product Manager — AI Platform",
        ))
        await update_application(db, sample.application_id, ApplicationUpdate(jd_text=E2E_SAMPLE_JD))
        summary["application_created"] = True
    summary["application_id"] = sample.application_id
    return summary
