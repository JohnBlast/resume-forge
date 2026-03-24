#!/usr/bin/env python3
"""
Seed test data: Jordan M. Ellison fictional PM persona.

Idempotent: skips profile if exists; seeds bullets, skills, few-shot, application if missing.
Run with backend at http://localhost:8000
"""

import sys
import requests

BASE = "http://localhost:8000/api"

PROFILE = {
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

BULLETS = [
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

SKILLS = {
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

FEW_SHOT = [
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

# Pre-generated resume: selected bullets for Aurora AI Platform PM role.
# Each tuple: (company, job_title, bullet_text_start) — matched against bullet bank.
# Rewritten text tailors the original for the AI Platform role.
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

PRE_GENERATED_COMPETENCIES = [
    {"category": "Leadership & Strategy", "skills": ["Roadmapping under uncertainty", "Stakeholder alignment and executive communication", "Cross-functional prioritization"], "omitted": False},
    {"category": "Technical & AI", "skills": ["ML product lifecycle and evaluation metrics", "API design and developer experience", "Data pipelines and experimentation design", "System reliability and SLO thinking"], "omitted": False},
    {"category": "Tools", "skills": ["Jira / Linear", "SQL (Snowflake, BigQuery)", "Amplitude / Mixpanel", "GitHub / CI visibility"], "omitted": False},
]


def main():
    try:
        r = requests.get(f"{BASE}/profile", timeout=5)
        if r.status_code != 200:
            print("Backend not reachable. Is it running at http://localhost:8000?")
            sys.exit(1)
        profile_exists = r.json() is not None
    except requests.RequestException as e:
        print(f"Cannot reach backend: {e}")
        sys.exit(1)

    if not profile_exists:
        print("Creating profile (Jordan M. Ellison)...")
        r = requests.post(f"{BASE}/profile", json=PROFILE, timeout=10)
        r.raise_for_status()
        print("  Profile created.")
    else:
        print("Profile exists, skipping creation.")

    # Bullets
    r = requests.get(f"{BASE}/bullet-bank", timeout=5)
    r.raise_for_status()
    bullets = r.json()
    if len(bullets) == 0:
        print("Seeding 14 bullets...")
        for company, title, start, end, early, text in BULLETS:
            requests.post(
                f"{BASE}/bullet-bank",
                json={
                    "company": company,
                    "job_title": title,
                    "date_range_start": start,
                    "date_range_end": end,
                    "early_career": early,
                    "bullet_text": text,
                },
                timeout=5,
            )
        print("  Bullets seeded.")
    else:
        print(f"Bullets already exist ({len(bullets)}), skipping.")

    # Skills
    r = requests.get(f"{BASE}/skills-bank", timeout=5)
    r.raise_for_status()
    skills = r.json()
    if len(skills) == 0:
        print("Seeding skills...")
        for category, skill_list in SKILLS.items():
            for skill in skill_list:
                requests.post(
                    f"{BASE}/skills-bank",
                    json={"skill_name": skill, "category": category},
                    timeout=5,
                )
        print("  Skills seeded.")
    else:
        print(f"Skills already exist ({len(skills)}), skipping.")

    # Few-shot: replace with 5 defaults
    r = requests.get(f"{BASE}/few-shot-examples", timeout=5)
    r.raise_for_status()
    examples = r.json()
    for ex in examples:
        requests.delete(f"{BASE}/few-shot-examples/{ex['example_id']}", timeout=5)
    for pair in FEW_SHOT:
        requests.post(
            f"{BASE}/few-shot-examples",
            json={"weak_bullet": pair["weak_bullet"], "strong_bullet": pair["strong_bullet"]},
            timeout=5,
        )
    print("Few-shot examples replaced with 5 defaults.")

    # Sample application
    r = requests.get(f"{BASE}/applications", timeout=5)
    r.raise_for_status()
    apps = [a for a in r.json() if a.get("company_name") == "Aurora Meridian Software"]
    if not apps:
        print("Creating sample application (Aurora Meridian Software)...")
        r = requests.post(
            f"{BASE}/applications",
            json={
                "company_name": "Aurora Meridian Software",
                "role_title": "Senior Product Manager - AI Platform",
            },
            timeout=5,
        )
        r.raise_for_status()
        app_id = r.json()["application_id"]
        requests.put(
            f"{BASE}/applications/{app_id}",
            json={"jd_text": SAMPLE_JD},
            timeout=5,
        )
        print(f"  Application created: {app_id}")
    else:
        app_id = apps[0]["application_id"]
        print("Sample application already exists.")

    # Pre-generated test resume (version with selected bullets, summary, competencies)
    r = requests.get(f"{BASE}/applications/{app_id}/versions", timeout=5)
    r.raise_for_status()
    versions = r.json()
    if len(versions) == 0:
        print("Adding pre-generated test resume...")
        r = requests.get(f"{BASE}/bullet-bank", timeout=5)
        r.raise_for_status()
        all_bullets = r.json()
        selected_bullets = []
        for company, title, text_start, rewritten in PRE_GENERATED_SELECTED:
            match = next(
                (b for b in all_bullets
                 if b["company"] == company and b["job_title"] == title
                 and (b["bullet_text"].startswith(text_start[:35]) or text_start[:30] in b["bullet_text"])),
                None,
            )
            if match:
                dr_start = match.get("date_range_start") or ""
                dr_end = match.get("date_range_end") or ""
                date_range = f"{dr_start} – {dr_end}".strip(" –") or None
                selected_bullets.append({
                    "source_bullet_id": match["bullet_id"],
                    "role_company": company,
                    "role_title": title,
                    "date_range": date_range,
                    "original_text": match["bullet_text"],
                    "rewritten_text": rewritten,
                    "display_mode": "expanded",
                    "relevance_score": 85,
                    "sort_order": len(selected_bullets),
                })
        r = requests.post(
            f"{BASE}/applications/{app_id}/versions",
            json={
                "summary_text": PRE_GENERATED_SUMMARY,
                "selected_bullets": selected_bullets,
                "competencies": PRE_GENERATED_COMPETENCIES,
            },
            timeout=10,
        )
        r.raise_for_status()
        print(f"  Pre-generated resume created (version {r.json().get('version_number', 1)}).")
    else:
        print("Pre-generated resume already exists.")

    print("Done.")


if __name__ == "__main__":
    main()
