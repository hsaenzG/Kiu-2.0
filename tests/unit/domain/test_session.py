"""Unit tests for Session domain model."""


from kiu.domain.models.session import Plan, Session


def test_free_plan_has_quota_when_under_limit():
    s = Session(session_id="s1", user_id="u1", plan=Plan.FREE, queries_used=10)
    assert s.has_quota()


def test_free_plan_no_quota_at_limit():
    s = Session(session_id="s1", user_id="u1", plan=Plan.FREE, queries_used=50)
    assert not s.has_quota()


def test_pro_plan_always_has_quota():
    s = Session(session_id="s1", user_id="u1", plan=Plan.PRO, queries_used=9999)
    assert s.has_quota()


def test_increment_usage_is_immutable():
    s = Session(session_id="s1", user_id="u1", plan=Plan.FREE, queries_used=5)
    s2 = s.increment_usage()
    assert s2.queries_used == 6
    assert s.queries_used == 5  # original unchanged
