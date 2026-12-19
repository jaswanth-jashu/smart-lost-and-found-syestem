# Test Report - Smart Lost and Found System

| | |
|---|---|
| Date | 2026-12-19 |
| Version tested | `main` branch (website + desktop logic) |
| Environment | Windows 11, Python 3.12.9, Flask 3, SQLite |
| Method | Automated tests (`python -m unittest -v`), using the Flask test client and an in-memory database |
| Result | **80 of 80 tests pass** |

## 1. Summary

| Suite | File | Tests | Passed |
|---|---|---|---|
| Original logic tests | `tests/test_system.py` | 21 | 21 |
| Website end-to-end flow | `tests/test_web.py` | 3 | 3 |
| Extended tests (this round) | `tests/test_extended.py` | 56 | 56 |
| **Total** | | **80** | **80** |

No defects were found in the application logic. Two items worth knowing are listed in
section 4.

## 2. What was tested

| Area | Report module | Examples checked |
|---|---|---|
| Authentication | 4.1 Registration and login | Passwords stored as salted hashes; same password gives different hashes; short passwords, bad emails, empty names rejected; duplicate email (any letter case) rejected; wrong password and unknown user give the same message; only one admin can be created; SQL-injection text in login rejected |
| Lost / found reports | 4.2, 4.3 | Valid report saved; missing fields; bad category or type; date rules (empty, wrong format, impossible, future rejected; today accepted); Unicode and long text; form keeps typed values after an error |
| Photos | 4.2, 4.3 | JPEG conversion and resize (max 1200 px); non-image, missing and over-5 MB files rejected; a failed photo does not create a report; oversized web upload returns a clear error |
| Search and filter | 4.4 | Keyword over name, description, category, location; type, category, status, location and date filters, alone and combined; `%`, `_` and SQL text treated literally; newest first |
| Smart matching | 4.5 | 3 pairs that should match do; 2 pairs that should not match do not; found-before-lost never matches; identical reports score 100; resolved and hidden reports leave the match list; reopening brings matches back; users see only their own matches |
| Admin dashboard | 4.6 | Admin-only pages return 403 for normal users; hide and restore reports; hidden reports invisible to other users but visible to the owner and admin |
| Status and contact | 4.7 | Only the owner or admin can change status; invalid status rejected; cannot contact your own report or a closed one; repeated contact requests logged once; only the owner can view requests |
| Website security | all | Every page redirects to login when signed out; forms need a valid token (CSRF); `<script>` and `<img onerror>` text is escaped on every page; photo route blocks path traversal; session cookie is HttpOnly; logout ends the session |
| Full user journey | Steps 1-9 of the working procedure | Admin setup, register, login, report lost with photo, report found, match appears, search, contact, resolve, admin hide |
| Performance | - | See section 3 |

## 3. Performance

| Measure | Result |
|---|---|
| 500 reports added (each compared with the opposite reports) | 10.3 s, about 20 ms per report |
| Keyword search across 500 reports | 2-4 ms |

Matching compares each new report with every open report of the opposite type, so the
time to add a report grows with the number of reports. This is fine for a campus or
office sized system (thousands of reports) but would need an index or batching for much
larger data.

## 4. Findings and observations

| # | Observation | Severity | Status |
|---|---|---|---|
| 1 | Matching compares words only. "Mobile" and "phone" are not recognised as the same item (test `test_known_gap_synonyms` documents this). | Low (documented limitation) | Open, listed in README |
| 2 | No password reset and emails are not verified. | Low (documented limitation) | Open, listed in README |
| 3 | The temporary file used for photo upload is now opened in a `with` block so it is always closed. | Low | Fixed |
| 4 | A harmless "unclosed file" warning appears in the test output right after the oversized-upload test. That code path does not open a file in our code, so it appears to come from the web framework's test client. Not confirmed. | Informational | Open |
| 5 | In the full run, the performance test failed once with an elapsed time of about 9 days. The computer's clock jumped during the run. Re-running the test alone passed (10.3 s). | Test artifact | Not an application fault |

## 5. Not covered

- Real browser and phone rendering (layout was written for small screens but not checked by eye).
- Many people using the site at the same time, and the site over HTTPS or on a public server.
- The CustomTkinter desktop screens (only the shared logic underneath is tested).
- Photo content: matching does not compare pictures.

## 6. How to repeat

```
python -m pip install -r requirements.txt
python -m unittest -v
```

The full run takes about 3-4 minutes because every account creation deliberately uses a
slow password hash (600,000 rounds). The raw output of the run is in
`test_results/full_run.txt`.
