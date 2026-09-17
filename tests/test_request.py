import pytest

from fanpulse.request import CATEGORIES, build_questions, build_state, chunks


def test_chunks_splits_into_fixed_sizes():
    assert list(chunks([1, 2, 3, 4, 5], 2)) == [[1, 2], [3, 4], [5]]


def test_chunks_of_empty_list_yields_nothing():
    assert list(chunks([], 10)) == []


def test_chunks_rejects_non_positive_size():
    with pytest.raises(ValueError):
        list(chunks([1, 2], 0))


def test_state_carries_each_comment_under_a_positional_id():
    state = build_state(["first", "second"], context="a match")
    assert state["context"] == "a match"
    assert state["comments"] == [
        {"id": 0, "text": "first"},
        {"id": 1, "text": "second"},
    ]


def test_one_question_is_built_per_comment():
    questions = build_questions(3)
    assert sorted(questions) == ["c0", "c1", "c2"]


def test_question_instructions_reference_that_comment_by_path():
    questions = build_questions(2)
    assert "`comments[1].text`" in questions["c1"].instructions


def test_every_question_offers_the_full_category_set():
    questions = build_questions(1)
    assert questions["c0"].criteria == CATEGORIES


def test_categories_include_a_no_match_outcome():
    # without this the model is forced to mislabel off-topic chatter
    assert "other" in CATEGORIES
