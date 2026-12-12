"""Tests cho Bonus B1: StickyRouter giữ nguyên cohort theo session."""

from lab.canary import StickyRouter


def test_sticky_when_ramping_up_percent():
    router = StickyRouter(salt="test-ramp-up")
    router.set_percent(5)
    # Tìm một session ban đầu rơi vào stable ở mức 5% nhưng bucket < 50
    sid = next(f"sess-{i}" for i in range(500) if 5 <= router.bucket(f"sess-{i}") < 50)
    assert router.assign(sid) == "stable"

    # Tăng tỉ lệ canary lên 50% và 100%: session đã mở vẫn phải giữ "stable"
    router.set_percent(50)
    assert router.assign(sid) == "stable"
    router.set_percent(100)
    assert router.assign(sid) == "stable"


def test_sticky_when_lowering_percent():
    router = StickyRouter(salt="test-ramp-down")
    router.set_percent(50)
    # Tìm một session ban đầu rơi vào canary ở mức 50% nhưng bucket >= 5
    sid = next(f"sess-{i}" for i in range(500) if 5 <= router.bucket(f"sess-{i}") < 50)
    assert router.assign(sid) == "canary"

    # Giảm tỉ lệ canary xuống 5% và 0%: session đang mở vẫn giữ "canary"
    router.set_percent(5)
    assert router.assign(sid) == "canary"
    router.set_percent(0)
    assert router.assign(sid) == "canary"


def test_abort_drains_and_routes_new_sessions_to_stable():
    router = StickyRouter(salt="test-abort")
    router.set_percent(100)
    assert router.assign("s-b") == "canary"
    assert router.assign("s-a") == "canary"

    to_drain = router.abort()
    assert to_drain == ["s-a", "s-b"]
    assert router.aborted is True
    assert router.canary_percent == 0

    # Session đang mở vẫn giữ canary cho tới khi end_session
    assert router.assign("s-a") == "canary"
    # Session mới đi vào stable
    assert router.assign("s-new") == "stable"

    # Sau khi đóng session và mở lại cùng ID, session mới đi vào stable
    router.end_session("s-a")
    assert router.assign("s-a") == "stable"
