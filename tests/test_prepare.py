from fanpulse.prepare import MAX_CHARS, is_usable, prepare


def test_deleted_comments_are_not_usable():
    assert not is_usable("[deleted]")
    assert not is_usable("[removed]")


def test_blank_comments_are_not_usable():
    assert not is_usable("")
    assert not is_usable("   \n  ")


def test_ordinary_comment_is_usable():
    assert is_usable("what a goal")


def test_long_comments_are_truncated_to_the_budget():
    prepared = prepare("x" * (MAX_CHARS + 500))
    assert len(prepared) == MAX_CHARS


def test_prepare_collapses_newlines_so_one_comment_stays_one_line():
    assert prepare("first\n\nsecond") == "first second"


def test_prepare_strips_surrounding_whitespace():
    assert prepare("  hello  ") == "hello"
