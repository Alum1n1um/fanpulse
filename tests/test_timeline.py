import pytest

from fanpulse.results import Classification
from fanpulse.timeline import timeline

KICKOFF = 1651690800.0  # 2022-05-04 19:00:00 UTC


def record(minute: float, category: str, probs: dict[str, float] | None = None):
    return Classification(
        comment_id=f"c{minute}{category}",
        created_utc=KICKOFF + minute * 60,
        category=category,
        confidence=0.9,
        probabilities=probs or {category: 1.0},
    )


def test_records_in_the_same_window_are_grouped_into_one_bucket():
    buckets = timeline(
        [record(1, "panic"), record(3, "panic")], kickoff_utc=KICKOFF, bucket_size=5
    )
    assert len(buckets) == 1
    assert buckets[0].minute == 0
    assert buckets[0].count == 2


def test_records_in_different_windows_produce_separate_buckets():
    buckets = timeline(
        [record(1, "panic"), record(7, "euphoria")],
        kickoff_utc=KICKOFF,
        bucket_size=5,
    )
    assert [b.minute for b in buckets] == [0, 5]


def test_share_is_the_fraction_of_comments_in_that_category():
    buckets = timeline(
        [record(1, "panic"), record(2, "panic"), record(3, "euphoria")],
        kickoff_utc=KICKOFF,
        bucket_size=5,
    )
    assert buckets[0].share("panic") == pytest.approx(2 / 3)
    assert buckets[0].share("euphoria") == pytest.approx(1 / 3)


def test_share_of_an_absent_category_is_zero():
    buckets = timeline([record(1, "panic")], kickoff_utc=KICKOFF, bucket_size=5)
    assert buckets[0].share("ref_blame") == 0.0


def test_mean_probability_averages_the_distributions_not_the_hard_labels():
    # both land on 'panic', but one is far less certain - the soft signal
    # should sit between them while the share would read a flat 1.0
    buckets = timeline(
        [
            record(1, "panic", {"panic": 1.0, "euphoria": 0.0}),
            record(2, "panic", {"panic": 0.6, "euphoria": 0.4}),
        ],
        kickoff_utc=KICKOFF,
        bucket_size=5,
    )
    assert buckets[0].share("panic") == 1.0
    assert buckets[0].mean_probability("panic") == pytest.approx(0.8)


def test_buckets_are_returned_in_chronological_order():
    buckets = timeline(
        [record(20, "panic"), record(2, "joke"), record(11, "abuse")],
        kickoff_utc=KICKOFF,
        bucket_size=5,
    )
    assert [b.minute for b in buckets] == [0, 10, 20]


def test_pre_kickoff_comments_land_in_negative_buckets():
    buckets = timeline([record(-7, "other")], kickoff_utc=KICKOFF, bucket_size=5)
    assert buckets[0].minute == -10


def test_empty_input_produces_no_buckets():
    assert timeline([], kickoff_utc=KICKOFF, bucket_size=5) == []
