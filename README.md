# anonymous-signup-cooldown

A tiny pure‑Python helper that, given the moment a signup was blocked because the connection looked anonymous, tells you when you may try again, whether the retry is safe, and what checklist you should run through. It never talks to any external service – just pure functions that operate on timestamps and flags.

## Where the idea comes from

During a free‑hosting trial I verified my email, but the provisioning step never finished. Both the cloud‑based browser I used and the phone browser were flagged as coming from an anonymous / proxy network, and the service imposed a ~24 hour temporary block. The UI only said “try again later”. I discovered that the account was stuck in a *verified‑but‑not‑provisioned* state, distinct from a completely fresh registration. Retrying too early might reset the timer (the service never clarified), so I needed a clear checklist: use a plain connection, keep the same account, finish provisioning instead of re‑registering. This tiny library codifies that experience.

## Design notes

* **Pure core** – `evaluate_cooldown(blocked_at_iso, now_iso, cooldown_hours=24, email_verified=False, provisioning_complete=False, retry_resets_cooldown=None)` takes ISO-8601 timestamp strings (a trailing `Z` is accepted) and plain flags; `retry_resets_cooldown` is `None` (unknown), `True`, or `False`. It returns a dict with the keys described in the Usage section. No I/O, no network, no clock of its own: the caller supplies `now`.
* **Status table** – The function maps the inputs to one of three high‑level statuses:
  * `complete` – provisioning already finished.
  * `cooling_down` – the cooldown period has not elapsed.
  * `ready_to_retry` – the earliest retry time is now or in the past.
* **Intermediate state** – When `email_verified` is true but `provisioning_complete` is false the state is reported as `verified_not_provisioned`; `provisioned` when provisioning is complete, otherwise `unverified`.
* **Checklist logic** – While cooling down, the checklist says not to retry yet and states the reset behaviour plainly: unknown (assume an early retry might reset the timer), resets, or does not reset. Once ready, it lists the retry steps: plain connection, same account, finish provisioning.
* **Shell‑only scope** – The package ships only a tiny CLI (`src/cli.py`) that parses command‑line flags and prints JSON. No credential handling, no browser automation, no HTTP calls.

## Usage

```bash
PYTHONPATH=. python3 -m src.cli \
    --blocked-at 2026-01-01T09:00:00+00:00 \
    --now 2026-01-02T10:00:00+00:00 \
    --cooldown-hours 24 \
    --email-verified
```

*Result*: status `ready_to_retry`, exit code **0**.

```bash
PYTHONPATH=. python3 -m src.cli \
    --blocked-at 2026-01-01T09:00:00+00:00 \
    --now 2026-01-01T20:00:00+00:00 \
    --cooldown-hours 24 \
    --email-verified
```

*Result*: status `cooling_down`, exit code **1**.

Both commands emit JSON on stdout, for example:

```json
{
  "status": "ready_to_retry",
  "earliest_retry_at": "2026-01-02T09:00:00+00:00",
  "hours_remaining": 0.0,
  "retry_allowed": true,
  "intermediate_state": "verified_not_provisioned",
  "checklist": [
    "disable proxy or VPN",
    "use a plain residential or mobile connection",
    "retry the same account instead of registering a duplicate",
    "finish provisioning after login"
  ],
  "explanation": "The account is ready to retry because the cooldown period has elapsed."
}
```

### Exit codes
* **0** – `ready_to_retry` (or `complete`).
* **1** – `cooling_down`.

Additional flags:

* `--provisioning-complete` – marks provisioning as already done; status becomes `complete`.
* `--retry-resets-cooldown {unknown,yes,no}` – tells the checklist how to warn about possible timer reset. Default is `unknown`.

## Tests

```bash
PYTHONPATH=. python3 -m unittest discover -s test -v
```

All tests are pure‑Python and live under `test/`.

## License

MIT – see the LICENSE file in the repository. 
