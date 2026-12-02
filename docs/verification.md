# Verification — Project 011

Observed on 2026-12-02 using Python 3.12.2 and the pinned project-local environment.

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 83 passed |
| Statement coverage | 408/427 = 95.55% |
| Branch coverage | 79/92 = 85.87% |
| Combined coverage | 93.83% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed from outside source checkout; isolated site-packages import and both entry points |
| Installed loopback HTTP smoke | Passed with actual Uvicorn server on 127.0.0.1 |

The suite verifies CRUD, persistence across application recreation, strict request
validation and safe error responses, combined filters, pagination and stable IDs,
UTC timestamps, repeated completion, reopening and transactional rollback.
Storage tests exercise exclusive creation, symlink/hardlink/permission rejection,
foreign-key setup, exact schema validation including unexpected triggers/views,
connection closure, query-only reads and failure cleanup. A deterministic regression
verifies that a journal disappearing during another request's commit does not
become a false database failure: companion checks use one `lstat` snapshot.
HTTP tests check actual
chunk counts, malformed length headers, disconnects and sanitized 500/503 responses.

The [actual installed HTTP transcript](demo.txt) records health, creation, combined
filtering, completion, repeated completion, reopening, validation failure, deletion
and a missing-resource response. The smoke verifier checks generated OpenAPI too.
All requests and databases are synthetic and local. No external endpoints were
queried by application tests or demonstrations.

The reproducible commands are in README and `.github/workflows/ci.yml`.
Coverage measures the in-process suite; installed subprocess execution is verified
separately and is not added to those percentages. No target was imposed on test
count or coverage. Remaining uncovered paths include defensive filesystem/cleanup
branches and module startup exercised by the installed smoke test.

One upstream Starlette warning says its HTTPX-based TestClient compatibility is
deprecated in favor of httpx2. HTTPX 0.28.1 satisfies Starlette's declared HTTPX
extra bound; all current tests pass. The warning was observed and not suppressed.
Pinned packages are version locked, not hash locked. The audit describes available
advisories at execution time, not a future security guarantee.

The exact public release, matching CI and consolidated portfolio/index evidence
are recorded separately in [project-report.md](project-report.md). Personal review,
walkthrough and the reserved due-date change remain pending.

The companion-file race correction was reverified with no-cache Ruff, all 83
tests, source/wheel builds and the clean installed-wheel loopback smoke. Logs are
retained locally in `.qa/race-fix-ruff.log`, `.qa/race-fix-format.log`,
`.qa/race-fix-pytest.log`, `.qa/race-fix-build.log` and
`.qa/race-fix-wheel.log`. Dependency results above are retained from the same
verified pinned environment; this correction changes no dependencies.
