from __future__ import annotations

from datetime import date
from decimal import Decimal

from core.signals.coverage_gap import benchmark_for, effective_cover, find_coverage_gaps, gap_title
from tests.builders import policy

TODAY = date(2026, 12, 2)
BABA_CLAUSES = (
    ("1.1", "Sum insured: Rs 3,00,000 per policy year for the insured person."),
    ("4.2", "Room rent: room, boarding and nursing charges are payable up to 1% of the sum insured per day."),
)


def babas() -> object:
    return policy("300000", cap_type="percent_of_sum_insured", cap_value="1.00", owner="Baba", clauses=BABA_CLAUSES)


def test_babas_policy_flags_the_room_rent_cap_citing_clause_4_2() -> None:
    target = babas()
    flags = find_coverage_gaps(target, benchmark_for("Pune (Hinjewadi)"), TODAY)  # type: ignore[arg-type]
    assert [flag.code for flag in flags] == ["room_rent_cap"]
    flag = flags[0]
    assert (flag.clause_ref, flag.values["cap_per_day"]) == ("4.2", "3000.00")
    assert "₹3,000 a day" in flag.detail and "₹5,000" in flag.detail
    assert gap_title(target, flags) == "Baba's policy: room-rent cap — consider a top-up"  # type: ignore[arg-type]


def test_own_policy_title() -> None:
    own = policy("300000", cap_type="fixed_per_day", cap_value="2000")
    flags = find_coverage_gaps(own, benchmark_for("Pune"), TODAY)
    assert gap_title(own, flags) == "Your policy: room-rent cap — consider a top-up"


def test_all_flag_types_in_priority_order() -> None:
    weak = policy(
        "200000",
        cap_type="fixed_per_day",
        cap_value="2000",
        copay="20",
        waiting={"pre_existing_diseases": {"months": 36, "ends_on": "2027-06-01"}},
        clauses=(
            ("2.3", "A co-pay of 20% applies to every claim."),
            ("5.1", "Cataract has a sub-limit of Rs 40,000."),
            ("6.1", "A waiting period of 36 months applies to pre-existing diseases."),
        ),
    )
    flags = find_coverage_gaps(weak, benchmark_for("Pune"), TODAY)
    assert [flag.code for flag in flags] == [
        "room_rent_cap",
        "copay",
        "sub_limit",
        "waiting_period",
        "sum_insured_below_benchmark",
    ]
    assert {flag.code: flag.clause_ref for flag in flags} == {
        "room_rent_cap": None,
        "copay": "2.3",
        "sub_limit": "5.1",
        "waiting_period": "6.1",
        "sum_insured_below_benchmark": None,
    }


def test_a_sound_policy_has_no_gaps() -> None:
    assert find_coverage_gaps(policy("500000"), benchmark_for("Pune"), TODAY) == []


def test_completed_waiting_periods_are_not_flagged() -> None:
    done = policy(
        "500000",
        waiting={"pre_existing_diseases": {"months": 24, "completed": True}, "maternity": {"ends_on": "2026-01-01"}},
    )
    assert find_coverage_gaps(done, benchmark_for("Pune"), TODAY) == []


def test_benchmarks_by_city() -> None:
    assert benchmark_for("Pune (Hinjewadi)").median_room_rent_per_day == Decimal("5000")
    assert benchmark_for("MUMBAI").typical_major_hospitalisation == Decimal("450000")
    unknown = benchmark_for("Nashik")
    assert (unknown.city, unknown.median_room_rent_per_day) == ("your city", Decimal("4500"))
    assert benchmark_for(None).city == "your city"


def test_effective_cover_applies_room_ratio_and_copay() -> None:
    pune = benchmark_for("Pune")
    assert effective_cover(babas(), pune) == Decimal("180000")  # type: ignore[arg-type]
    assert effective_cover(policy("300000", copay="10"), pune) == Decimal("270000")
    assert effective_cover(policy("300000", cap_type="fixed_per_day", cap_value="9000"), pune) == Decimal("300000")
