#!/usr/bin/env python3
"""Create and verify data fingerprints for regression safety."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


DEFAULT_DB_PATH = _project_root() / "data" / "resumeforge.db"
DEFAULT_SNAPSHOT_PATH = _project_root() / "data" / "regression-baseline.json"


def _sha_rows(conn: sqlite3.Connection, query: str) -> str:
    digest = hashlib.sha256()
    for row in conn.execute(query):
        digest.update(json.dumps(list(row), ensure_ascii=True).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    )
    return cur.fetchone() is not None


def collect_state(db_path: Path) -> Dict[str, Any]:
    if not db_path.exists():
        raise FileNotFoundError("Database not found: %s" % db_path)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        user_profile_cols = {
            r[1] for r in conn.execute("PRAGMA table_info(user_profiles)").fetchall()
        }

        tables = [
            "user_profiles",
            "bullet_bank_entries",
            "skills_bank_entries",
            "few_shot_examples",
            "applications",
            "application_versions",
            "extracted_jd_requirements",
            "selected_bullets",
            "hr_reports",
            "relevance_rankings",
        ]
        counts: Dict[str, int] = {}
        for table in tables:
            if _table_exists(conn, table):
                counts[table] = int(conn.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0])

        _prof_cols = [
            "profile_id",
            "full_name",
            "location",
            "email",
            "phone",
            "linkedin_url",
            "target_titles",
            "target_industries",
            "seniority_level",
            "employment_type",
            "preferred_tone",
            "max_bullets_per_role",
            "min_bullets_per_role",
            "bullet_preserve_threshold",
        ]
        if "export_doc_title_template" in user_profile_cols:
            _prof_cols.append("export_doc_title_template")
        for _qa_col in (
            "qa_tone_source",
            "qa_tone_preset",
            "qa_writing_sample",
            "qa_tone_profile",
        ):
            if _qa_col in user_profile_cols:
                _prof_cols.append(_qa_col)
        _prof_sel = ", ".join(_prof_cols)
        profile_row = conn.execute(
            f"SELECT {_prof_sel} FROM user_profiles WHERE profile_id = 'profile_default'"
        ).fetchone()
        profile = dict(profile_row) if profile_row else None

        _up_hash_cols = (
            "profile_id, full_name, location, email, phone, linkedin_url, "
            "target_titles, target_industries, seniority_level, employment_type, "
            "preferred_tone, max_bullets_per_role, min_bullets_per_role, bullet_preserve_threshold, static_prompt"
        )
        if "export_doc_title_template" in user_profile_cols:
            _up_hash_cols += ", export_doc_title_template"
        for _qa_col in (
            "qa_tone_source",
            "qa_tone_preset",
            "qa_writing_sample",
            "qa_tone_profile",
        ):
            if _qa_col in user_profile_cols:
                _up_hash_cols += ", " + _qa_col

        hashes: Dict[str, str] = {
            "user_profiles": _sha_rows(
                conn,
                f"SELECT {_up_hash_cols} FROM user_profiles ORDER BY profile_id",
            ),
            "bullet_bank_entries": _sha_rows(
                conn,
                "SELECT bullet_id, company, job_title, date_range_start, date_range_end, "
                "start_month, start_year, end_month, end_year, bullet_text, early_career "
                "FROM bullet_bank_entries ORDER BY bullet_id",
            ),
            "skills_bank_entries": _sha_rows(
                conn,
                "SELECT skill_id, skill_name, category FROM skills_bank_entries ORDER BY skill_id",
            ),
            "few_shot_examples": _sha_rows(
                conn,
                "SELECT example_id, weak_bullet, strong_bullet FROM few_shot_examples ORDER BY example_id",
            ),
            "applications": (
                _sha_rows(
                    conn,
                    "SELECT application_id, company_name, role_title, status, jd_text, dynamic_prompt, company_profile, "
                    "include_early_careers, resume_excluded_positions "
                    "FROM applications ORDER BY application_id",
                )
                if "resume_excluded_positions"
                in [row[1] for row in conn.execute("PRAGMA table_info(applications)").fetchall()]
                else _sha_rows(
                    conn,
                    "SELECT application_id, company_name, role_title, status, jd_text, dynamic_prompt, company_profile, "
                    "include_early_careers "
                    "FROM applications ORDER BY application_id",
                )
            ),
            "application_versions": (
                _sha_rows(
                    conn,
                    "SELECT version_id, application_id, version_number, trigger, summary_text, export_doc_url "
                    "FROM application_versions ORDER BY version_id",
                )
                if "export_doc_url"
                in [
                    row[1]
                    for row in conn.execute("PRAGMA table_info(application_versions)").fetchall()
                ]
                else _sha_rows(
                    conn,
                    "SELECT version_id, application_id, version_number, trigger, summary_text "
                    "FROM application_versions ORDER BY version_id",
                )
            ),
        }

        # Optional tables (added in later migrations)
        if _table_exists(conn, "extracted_jd_requirements"):
            cols = {r[1] for r in conn.execute("PRAGMA table_info(extracted_jd_requirements)").fetchall()}
            base_cols = ["extraction_id", "application_id", "explicit_requirements", "implicit_requirements", "key_skills", "seniority_signals", "extracted_keywords"]
            if "valued_adjacent_capabilities" in cols:
                base_cols.append("valued_adjacent_capabilities")
            sel = ", ".join(c for c in base_cols if c in cols)
            hashes["extracted_jd_requirements"] = _sha_rows(
                conn,
                f"SELECT {sel} FROM extracted_jd_requirements ORDER BY extraction_id",
            )
        if _table_exists(conn, "selected_bullets"):
            hashes["selected_bullets"] = _sha_rows(
                conn,
                "SELECT selected_bullet_id, version_id, source_bullet_id, role_company, role_title, "
                "date_range, original_text, rewritten_text, display_mode, checker_status "
                "FROM selected_bullets ORDER BY selected_bullet_id",
            )
        if _table_exists(conn, "hr_reports"):
            hashes["hr_reports"] = _sha_rows(
                conn,
                "SELECT report_id, version_id, overall_score, overall_recommendation "
                "FROM hr_reports ORDER BY report_id",
            )
        if _table_exists(conn, "relevance_rankings"):
            hashes["relevance_rankings"] = _sha_rows(
                conn,
                "SELECT ranking_id, version_id, bullet_id, relevance_score, selected_by_ai "
                "FROM relevance_rankings ORDER BY ranking_id",
            )

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "database_path": str(db_path.resolve()),
            "counts": counts,
            "profile_default": profile,
            "hashes": hashes,
        }
    finally:
        conn.close()


def _save_snapshot(snapshot_path: Path, state: Dict[str, Any]) -> None:
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(json.dumps(state, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _verify_snapshot(snapshot_path: Path, current: Dict[str, Any], allow_data_changes: bool) -> int:
    if not snapshot_path.exists():
        print("ERROR: Snapshot missing: %s" % snapshot_path, file=sys.stderr)
        return 2

    baseline = json.loads(snapshot_path.read_text(encoding="utf-8"))
    failures: List[str] = []

    if not allow_data_changes:
        if baseline.get("counts") != current.get("counts"):
            failures.append("Row counts changed.")

        base_profile = baseline.get("profile_default")
        current_profile = current.get("profile_default")
        if base_profile != current_profile:
            failures.append("profile_default changed.")

        if baseline.get("hashes") != current.get("hashes"):
            failures.append("Table content hash changed.")

    if failures:
        print("REGRESSION CHECK FAILED", file=sys.stderr)
        for item in failures:
            print("- %s" % item, file=sys.stderr)
        print("\nBaseline: %s" % snapshot_path, file=sys.stderr)
        print("Tip: intentional data changes can use --allow-data-changes", file=sys.stderr)
        return 1

    print("Regression fingerprint verification passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Create/verify ResumeForge regression fingerprints.")
    sub = parser.add_subparsers(dest="command", required=True)

    snap = sub.add_parser("snapshot", help="Create baseline fingerprint.")
    snap.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path")
    snap.add_argument("--output", type=Path, default=DEFAULT_SNAPSHOT_PATH)

    verify = sub.add_parser("verify", help="Verify current fingerprint against baseline.")
    verify.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path")
    verify.add_argument("--input", type=Path, default=DEFAULT_SNAPSHOT_PATH, help="Baseline snapshot JSON path")
    verify.add_argument("--allow-data-changes", action="store_true")

    args = parser.parse_args()

    db_path = Path(args.db).resolve()
    if args.command == "snapshot":
        state = collect_state(db_path)
        _save_snapshot(args.output, state)
        print("Wrote baseline snapshot: %s" % args.output)
        return 0

    state = collect_state(db_path)
    return _verify_snapshot(args.input, state, allow_data_changes=args.allow_data_changes)


if __name__ == "__main__":
    raise SystemExit(main())
