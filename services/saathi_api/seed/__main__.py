"""Seed the Rahul scenario without a running server: python -m saathi_api.seed [--no-family-circle]"""

from __future__ import annotations

import argparse

from db.session import session_scope
from saathi_api.seed.rahul import seed_rahul


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-family-circle", action="store_true", help="leave Baba's Family Circle for the demo")
    args = parser.parse_args()
    with session_scope() as session:
        summary = seed_rahul(session, include_family_circle=not args.no_family_circle)
    print(f"Seeded {summary.fixture_id}: {summary.counts} (audit entry #{summary.audit_seq})")


if __name__ == "__main__":
    main()
