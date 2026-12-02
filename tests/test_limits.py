from resume_ab.limits import RateLimiter, Rule

RULE = Rule("test", 3, 60)


def test_hits_past_the_limit_wait_for_the_oldest_to_age_out():
    now = [0.0]
    limiter = RateLimiter(clock=lambda: now[0])
    assert [limiter.hit(RULE, "a") for _ in range(3)] == [None, None, None]
    now[0] = 10
    assert limiter.hit(RULE, "a") == 50
    assert limiter.hit(RULE, "b") is None
    now[0] = 60.5
    assert limiter.hit(RULE, "a") is None


def test_retry_after_reads_without_counting():
    limiter = RateLimiter(clock=lambda: 0.0)
    for _ in range(5):
        assert limiter.retry_after(RULE, "a") is None
    for _ in range(3):
        limiter.record(RULE, "a")
    assert limiter.retry_after(RULE, "a") == 60


def test_a_flood_of_keys_stays_bounded_and_keeps_recent_ones():
    limiter = RateLimiter(clock=lambda: 0.0, max_keys=100)
    for _ in range(3):
        limiter.record(RULE, "busy")
    for index in range(500):
        limiter.record(RULE, f"key-{index}")
        limiter.retry_after(RULE, "busy")
        if index % 40 == 0:
            limiter.record(RULE, "busy")
    assert len(limiter._hits) <= 101
    assert limiter.retry_after(RULE, "busy") is not None


def test_a_disabled_limiter_never_blocks():
    limiter = RateLimiter(enabled=False)
    assert all(limiter.hit(RULE, "a") is None for _ in range(10))
