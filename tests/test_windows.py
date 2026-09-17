from fanpulse.windows import match_minute, bucket_of


KICKOFF = 1651690800.0  # 2022-05-04 19:00:00 UTC


def test_comment_at_kickoff_is_minute_zero():
    assert match_minute(KICKOFF, KICKOFF) == 0


def test_comment_ninety_seconds_in_is_minute_one():
    assert match_minute(KICKOFF + 90, KICKOFF) == 1


def test_comment_before_kickoff_is_negative():
    assert match_minute(KICKOFF - 300, KICKOFF) == -5


def test_bucket_groups_minutes_into_fixed_windows():
    assert bucket_of(0, size=5) == 0
    assert bucket_of(4, size=5) == 0
    assert bucket_of(5, size=5) == 5
    assert bucket_of(93, size=5) == 90


def test_bucket_of_negative_minute_floors_away_from_zero():
    # a comment 3 minutes before kickoff belongs to the -5 bucket, not 0
    assert bucket_of(-3, size=5) == -5
