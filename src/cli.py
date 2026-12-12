import argparse
import json

try:
    from .cooldown import evaluate_cooldown
except ImportError:  # pragma: no cover
    from cooldown import evaluate_cooldown


_RESET_CHOICES = {"unknown": None, "yes": True, "no": False}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check whether an account retry is out of cooldown."
    )
    parser.add_argument("--blocked-at", required=True)
    parser.add_argument("--now", required=True)
    parser.add_argument("--cooldown-hours", type=float, default=24)
    parser.add_argument("--email-verified", action="store_true")
    parser.add_argument("--provisioning-complete", action="store_true")
    parser.add_argument(
        "--retry-resets-cooldown",
        choices=sorted(_RESET_CHOICES),
        default="unknown",
    )

    args = parser.parse_args(argv)
    result = evaluate_cooldown(
        blocked_at_iso=args.blocked_at,
        now_iso=args.now,
        cooldown_hours=args.cooldown_hours,
        email_verified=args.email_verified,
        provisioning_complete=args.provisioning_complete,
        retry_resets_cooldown=_RESET_CHOICES[args.retry_resets_cooldown],
    )
    print(json.dumps(result))
    return 0 if result["status"] in ("ready_to_retry", "complete") else 1


if __name__ == "__main__":
    raise SystemExit(main())
