from dataclasses import dataclass

from fanpulse.reddit import RawComment
from fanpulse.results import cost_usd, records_from


@dataclass
class FakeChoiceAnswer:
    """Stands in for the SDK's ChoiceAnswer, which is a plain data carrier."""

    choice: str
    confidence: float
    probabilities: dict[str, float]


def comment(cid: str, ts: float) -> RawComment:
    return RawComment(id=cid, body="text", created_utc=ts, score=1)


def test_each_answer_is_paired_with_its_comment_by_position():
    comments = [comment("aaa", 100.0), comment("bbb", 200.0)]
    answers = {
        "c0": FakeChoiceAnswer("panic", 0.9, {"panic": 0.9, "other": 0.1}),
        "c1": FakeChoiceAnswer("euphoria", 0.8, {"euphoria": 0.8, "other": 0.2}),
    }

    records = records_from(answers, comments)

    assert [r.comment_id for r in records] == ["aaa", "bbb"]
    assert [r.category for r in records] == ["panic", "euphoria"]


def test_record_keeps_the_comment_timestamp_for_the_timeline():
    records = records_from(
        {"c0": FakeChoiceAnswer("panic", 0.9, {"panic": 0.9})},
        [comment("aaa", 1651690800.0)],
    )
    assert records[0].created_utc == 1651690800.0


def test_record_keeps_the_full_probability_distribution():
    dist = {"panic": 0.55, "euphoria": 0.45}
    records = records_from(
        {"c0": FakeChoiceAnswer("panic", 0.1, dist)}, [comment("aaa", 1.0)]
    )
    assert records[0].probabilities == dist


def test_a_missing_answer_drops_that_comment_rather_than_misaligning_the_rest():
    comments = [comment("aaa", 1.0), comment("bbb", 2.0), comment("ccc", 3.0)]
    answers = {
        "c0": FakeChoiceAnswer("panic", 0.9, {"panic": 0.9}),
        "c2": FakeChoiceAnswer("joke", 0.7, {"joke": 0.7}),
    }

    records = records_from(answers, comments)

    assert [r.comment_id for r in records] == ["aaa", "ccc"]


def test_cost_is_charged_on_input_tokens_only():
    # $42 per billion input tokens; output tokens are free
    assert cost_usd(1_000_000) == 0.042


def test_cost_of_no_tokens_is_zero():
    assert cost_usd(0) == 0.0
