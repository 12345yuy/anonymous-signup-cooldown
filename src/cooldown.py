from datetime import datetime, timedelta, timezone


_ALLOWED_OUTCOMES = {"blocked", "ready", "succeeded"}


def _parse_iso(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be an ISO-8601 string")
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError("invalid ISO-8601 timestamp: {!r}".format(value)) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _reset_checklist_item(retry_resets_cooldown):
    if retry_resets_cooldown is None:
        return "unknown whether an early retry resets the timer; assume it might"
    if retry_resets_cooldown is True:
        return "an early retry resets the cooldown timer"
    if retry_resets_cooldown is False:
        return "an early retry does not reset the cooldown timer"
    raise ValueError("retry_resets_cooldown must be None, True, or False")


def evaluate_cooldown(
    blocked_at_iso,
    now_iso,
    cooldown_hours=24,
    email_verified=False,
    provisioning_complete=False,
    retry_resets_cooldown=None,
):
    if cooldown_hours <= 0:
        raise ValueError("cooldown_hours must be greater than 0")

    blocked_at = _parse_iso(blocked_at_iso)
    now = _parse_iso(now_iso)

    if now < blocked_at:
        raise ValueError("now must not be earlier than blocked_at")

    earliest_retry = blocked_at + timedelta(hours=cooldown_hours)
    earliest_retry_at = earliest_retry.isoformat()
    seconds_remaining = (earliest_retry - now).total_seconds()
    hours_remaining = round(max(0.0, seconds_remaining / 3600.0), 2)

    if provisioning_complete:
        intermediate_state = "provisioned"
    elif email_verified:
        intermediate_state = "verified_not_provisioned"
    else:
        intermediate_state = "unverified"

    if provisioning_complete:
        status = "complete"
        retry_allowed = False
        hours_remaining = 0.0
        checklist = []
        explanation = (
            "Provisioning is already complete, so the account does not need a retry."
        )
    elif now < earliest_retry:
        status = "cooling_down"
        retry_allowed = False
        checklist = [
            "do not retry yet",
            "prepare a plain connection without proxy or VPN for the retry",
            _reset_checklist_item(retry_resets_cooldown),
        ]
        explanation = "The account is cooling down until {}.".format(
            earliest_retry_at
        )
    else:
        status = "ready_to_retry"
        retry_allowed = True
        checklist = [
            "disable proxy or VPN",
            "use a plain residential or mobile connection",
            "retry the same account instead of registering a duplicate",
            "finish provisioning after login",
        ]
        explanation = (
            "The account is ready to retry because the cooldown period has elapsed."
        )

    return {
        "status": status,
        "earliest_retry_at": earliest_retry_at,
        "hours_remaining": hours_remaining,
        "retry_allowed": retry_allowed,
        "intermediate_state": intermediate_state,
        "checklist": checklist,
        "explanation": explanation,
    }


def summarize_attempts(attempts):
    count = 0
    blocked_count = 0
    success_count = 0
    last_outcome = None

    for attempt in attempts:
        if not isinstance(attempt, dict):
            raise ValueError("each attempt must be a dict with an outcome")
        outcome = attempt.get("outcome")
        if outcome not in _ALLOWED_OUTCOMES:
            raise ValueError("unknown attempt outcome: {!r}".format(outcome))
        count += 1
        if outcome == "blocked":
            blocked_count += 1
        elif outcome == "succeeded":
            success_count += 1
        last_outcome = outcome

    return {
        "count": count,
        "blocked_count": blocked_count,
        "success_count": success_count,
        "last_outcome": last_outcome,
    }
