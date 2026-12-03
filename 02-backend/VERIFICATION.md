# Verification record

Consolidated backend prepared on 2026-11-19.

## Already observed in the student's MySQL environment

The user supplied successful outputs for the earlier version's registration, login/current user, public item list/detail/search, category validation, publication, my items, removal/relisting, seller ownership restriction, buyer inquiry, seller reply and reservation. The uploaded app.py contains these routes. It does not contain cancellation/completion.

## Checks performed on the consolidated package

Python syntax compilation succeeded. The included smoke_check.py completed 46 HTTP requests successfully in an isolated SQLite compatibility environment. That adapter used the supplied SQLite schema/mock data, translated parameter markers and removed FOR UPDATE. Response data was additionally checked with assertions, including ownership, Chinese text, exact monetary strings, images, parent-category filtering, private conversations and final transaction state.

The workflow included registration (three distinct users), duplicate registration, wrong password, login, identity, invalid filters, publication, details, searching, my items, forbidden modification, removal/relisting, inquiries/replies, outsider conversation isolation, recipient-only read marking, reservation, repeated reservation conflict, cancellation, reuse after cancellation, completion, invalid reopening, transaction visibility, logout and anonymous access rejection.

Additional local checks covered legacy SHA-256 migration; malformed JSON; invalid image URL; rejected unconfigured browser origin; preserved JSON 404 errors; extreme Decimal input; stale-user session invalidation; and an injected error after transaction insertion but before item update. The rollback check confirmed no transaction record remained and the item was still available.

## Not established by these checks

The verification host has no MySQL server. SQLite compatibility checks cannot verify InnoDB locking, concurrent reservation behaviour, MySQL-specific execution plans, index speedups, or the final frontend. They are not performance evidence. Do not report them as actual MySQL end-to-end tests.

## Completed concentrated check on the student's Mac

The student ran the supplied smoke_check.py against the consolidated backend and MySQL 8.4.13 on the Mac on 2026-11-19 and supplied the following result:

```text
ALL 46 HTTP checks passed. Test item_id=302, transaction_id=84
Test records were retained; no existing records were reset or deleted.
```

This establishes that all 46 HTTP checks and their associated response assertions completed on that MySQL environment. It does not establish frontend integration, concurrent load behaviour or query performance. The script retained its dedicated test records and did not reset existing tables. Existing item 301 / transaction 83 was not modified by this check.

D should additionally test real concurrent reservations, assess query plans/timings and run full frontend workflows. Record actual measurements separately.
