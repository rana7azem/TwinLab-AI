# PostgreSQL local development

The Compose setup uses PostgreSQL 17 and the existing named volume twinlab_postgres_data. Windows PostgreSQL 18 also listened on 5432 on the original workstation. The same credential that failed there succeeded on Docker TCP and on the new published port. The cluster identifier matched before and after the port change.

| Process | Host | Port | Database |
| --- | --- | --- | --- |
| Compose backend | db | 5432 | twinlab |
| Windows backend and Alembic | 127.0.0.1 | 55432 | twinlab |
| Opt-in Windows integration tests and test migrations | 127.0.0.1 | 55432 | twinlab_test |
| Windows backend to PostgreSQL 17 in WSL2 | 127.0.0.1 | 15432 | twinlab |
| Windows test runner to the same WSL2 cluster | 127.0.0.1 | 15432 | twinlab_test |

## Native WSL2 alternative

The verified workstation uses native PostgreSQL 17.12 in WSL2 with a Windows loopback
endpoint at 15432. That port is workstation-specific. Confirm forwarding and the
intended cluster before migration. No Docker database is needed for this option.
Use an authorized local role and distinct development and test databases. In Windows
PowerShell check `Test-NetConnection 127.0.0.1 -Port 15432` and set
`$env:DATABASE_PORT='15432'` in each backend shell. Use the SQL identity checks below.
Keep credentials private and avoid exposing PostgreSQL to external interfaces.

## Docker setup

For a new checkout only, copy .env.example to .env in the repository root. Supply POSTGRES_PASSWORD locally. For an existing volume use the existing role password. POSTGRES_USER and POSTGRES_DB default to twinlab. Set DATABASE_HOST=127.0.0.1 and DATABASE_PORT=55432 for the host. Compose supplies its backend with db and 5432 internally. Publishing is restricted to loopback. Avoid committing .env or displaying environment values. In root .env use single quotes around a password containing interpolation characters.

From the repository root in PowerShell:

```powershell
docker compose config --quiet
docker compose up -d db
docker compose ps
docker compose exec db psql -X -h 127.0.0.1 -U twinlab -d twinlab_test -W -c "SELECT current_database(), current_user;"
```

The test database already exists on this workstation. On a new cluster only, an authorized owner can create it once with `docker compose exec db createdb -U twinlab twinlab_test`. Never replace a volume to troubleshoot credentials. Changing the container password variable does not rotate a role in an initialized database. pg_isready checks availability and cannot prove that a particular password works.

## Python and Alembic

Both use the same SQLAlchemy URL builder. Pydantic loads root .env then backend/.env. Process variables override file values for the same key. An explicit DATABASE_URL takes precedence over component settings. Leave it unset for the normal setup. Passwords in component settings are raw. SQLAlchemy URL.create handles reserved characters. An explicit URL requires percent-encoding the password exactly once. Restart Python after configuration changes because settings and the engine are cached.

Run from the repository root in a new PowerShell session:

```powershell
Set-Location backend
$py = '.\.venv\Scripts\python.exe'
Get-ChildItem Env: | Where-Object Name -Match '^(DATABASE_|POSTGRES_|PG|TWINLAB_)' | Select-Object Name
Remove-Item Env:DATABASE_URL, Env:TWINLAB_POSTGRES_TESTS -ErrorAction SilentlyContinue
& $py -c "from app.core.database import get_engine; c=get_engine().connect(); print(c.exec_driver_sql('SELECT current_database(),current_user,version()').one())"
& $py -m alembic current
```

Expect twinlab and PostgreSQL 17. Check for stale URL entries in both local files if the result differs. To diagnose a port collision use `Get-NetTCPConnection -State Listen -LocalPort 5432,55432 | Select-Object LocalAddress,LocalPort,OwningProcess` and `Get-Process -Id <PID>`. Compare with `docker compose port db 5432`. With sufficient privileges, compare `SELECT system_identifier FROM pg_control_system()` through both clients. Do not print raw Docker inspection data, unfiltered Compose configuration or connection URLs.

For an authorized development setup only, after confirming `twinlab` and the correct
server, run `& $py -m alembic upgrade f900063` and `& $py -m alembic check`. Provision
the [local engineer](f9-task-03-persistence.md#local-development-identity) and restart
the API. Never run automated writes against that database. The current head is
`f900063` for both databases. Earlier foundation revisions alone are insufficient.

## Test migrations and execution

Continue in backend. Use the test flag in a dedicated process environment. Keep it set for both Alembic and pytest. This supersedes the earlier generic suffix guidance in Task 03. Only twinlab_test is accepted. An explicit URL aimed at development fails before connection. Online migrations and tests also verify the actual connected database. Without the flag, Alembic targets the configured development connection and the integration tests skip.

```powershell
$env:TWINLAB_POSTGRES_TESTS = '1'
try {
    & $py -c "from app.core.database import get_engine,verify_test_database; c=get_engine().connect(); verify_test_database(c); print('Verified twinlab_test')"
    if ($LASTEXITCODE) { throw 'Unsafe or unavailable test target' }
    & $py -m alembic current
    if ($LASTEXITCODE) { throw 'Cannot inspect migration status' }
    & $py -m alembic upgrade head
    if ($LASTEXITCODE) { throw 'Test migration failed' }
    & $py -m alembic check
    if ($LASTEXITCODE) { throw 'Schema drift' }
    & $py -m pytest -q tests/test_experiment_postgres.py
    if ($LASTEXITCODE) { throw 'Integration tests failed' }
    & $py -m pytest
    if ($LASTEXITCODE) { throw 'Backend tests failed' }
    & $py -m ruff check .
} finally {
    Remove-Item Env:TWINLAB_POSTGRES_TESTS -ErrorAction SilentlyContinue
}
```

The fixture checks migration heads before tests and never migrates automatically. Session tests roll back. The two-writer test commits unique records in twinlab_test to exercise real transaction isolation. No cross-database cleanup or destructive reset is needed.
