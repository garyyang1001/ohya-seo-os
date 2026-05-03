#!/usr/bin/env python3
"""Shared PostgreSQL helper for Ohya SEO Growth OS.

Safety rules:
- Never print DATABASE_URI / POSTGRES_URL / connection strings.
- Default commands are read-only or dry-run unless explicitly told otherwise.
- Production migrations are blocked by CLI policy; helpers only provide primitives.
"""
from __future__ import annotations

import os
import re
import subprocess
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

try:
    import psycopg
    from psycopg.rows import dict_row
except Exception:  # pragma: no cover
    psycopg = None
    dict_row = None

ROOT = Path('/Users/garyyang/clients/ohya')
MIGRATIONS_DIR = ROOT / 'data' / 'seo-os' / 'migrations'
SAFE_ENV_KEYS = (
    'SEO_OS_DATABASE_URI',
    'DATABASE_URI',
    'POSTGRES_URL',
    'POSTGRES_URI',
    'PGDATABASE',
)


class SeoOsDbError(RuntimeError):
    pass


@dataclass(frozen=True)
class DbConfig:
    uri: str | None
    source: str | None

    @property
    def configured(self) -> bool:
        return bool(self.uri)


def load_dotenv(path: str | Path) -> None:
    """Load env vars from a .env-like file without overriding existing env.

    Values are never printed by this helper.
    """
    p = Path(path)
    if not p.exists():
        return
    for raw in p.read_text(errors='ignore').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_default_env_files() -> None:
    """Load known non-secret paths. Does not print content."""
    for p in (
        ROOT / 'data' / 'seo-os' / '.env.local',
        ROOT / '.env',
        ROOT / 'profiles' / 'coordinator' / '.env',
        ROOT / 'repos' / 'ohya-payload' / '.env',
    ):
        load_dotenv(p)


def get_db_config(load_env: bool = True) -> DbConfig:
    if load_env:
        load_default_env_files()
    for key in ('SEO_OS_DATABASE_URI', 'DATABASE_URI', 'POSTGRES_URL', 'POSTGRES_URI'):
        val = os.environ.get(key)
        if val:
            return DbConfig(uri=val, source=key)
    # libpq-style env can be enough for psycopg/psql.
    if os.environ.get('PGDATABASE') or os.environ.get('PGHOST'):
        return DbConfig(uri=None, source='PG*')
    return DbConfig(uri=None, source=None)


def redacted_config_status() -> dict[str, Any]:
    load_default_env_files()
    present = {key: bool(os.environ.get(key)) for key in SAFE_ENV_KEYS}
    return {
        'configured': any(present.values()) or bool(os.environ.get('PGHOST')),
        'source': get_db_config(load_env=False).source,
        'present_keys': present,
        'pg_host_present': bool(os.environ.get('PGHOST')),
        'secret_redacted': True,
    }


@contextmanager
def connect(autocommit: bool = False):
    if psycopg is None:
        raise SeoOsDbError('psycopg is not installed')
    cfg = get_db_config()
    if not cfg.configured:
        raise SeoOsDbError('No DB connection configured. Set SEO_OS_DATABASE_URI or DATABASE_URI in environment.')
    if cfg.uri:
        conn = psycopg.connect(cfg.uri, autocommit=autocommit, row_factory=dict_row)
    else:
        conn = psycopg.connect(autocommit=autocommit, row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


def query_json(sql: str, params: Iterable[Any] | None = None) -> list[dict[str, Any]]:
    """Execute SQL and return rows as dicts.

    Commits successful statements, including INSERT/UPDATE ... RETURNING used by
    the CLI helpers. This keeps each CLI invocation atomic and visible to the
    next invocation.
    """
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or [])
            rows = [] if cur.description is None else list(cur.fetchall())
        conn.commit()
        return rows


def execute(sql: str, params: Iterable[Any] | None = None, *, dry_run: bool = False) -> dict[str, Any]:
    if dry_run:
        return {'dry_run': True, 'sql_preview': sql[:500], 'params_count': len(list(params or []))}
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or [])
            rowcount = cur.rowcount
        conn.commit()
    return {'dry_run': False, 'rowcount': rowcount}


def split_sql_statements(sql: str) -> list[str]:
    """Small SQL splitter good enough for current migrations.

    It ignores semicolons in single quoted strings and line comments.
    """
    statements: list[str] = []
    buf: list[str] = []
    in_single = False
    in_line_comment = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < len(sql) else ''
        if in_line_comment:
            buf.append(ch)
            if ch == '\n':
                in_line_comment = False
            i += 1
            continue
        if not in_single and ch == '-' and nxt == '-':
            in_line_comment = True
            buf.append(ch); buf.append(nxt); i += 2
            continue
        if ch == "'":
            in_single = not in_single
            buf.append(ch); i += 1
            continue
        if ch == ';' and not in_single:
            stmt = ''.join(buf).strip()
            if stmt:
                statements.append(stmt + ';')
            buf = []
            i += 1
            continue
        buf.append(ch); i += 1
    tail = ''.join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def validate_sql_files(paths: list[Path]) -> list[dict[str, Any]]:
    results = []
    for path in paths:
        text = path.read_text()
        statements = split_sql_statements(text)
        issues = []
        if not statements:
            issues.append('no statements')
        if path.name.startswith('002') and 'CREATE SCHEMA IF NOT EXISTS seo_os' not in text:
            # Not fatal if applied after 001, but dry-run plan should make dependency explicit.
            issues.append('depends on 001_create_seo_os_core.sql for schema/tasks')
        results.append({
            'path': str(path),
            'statements': len(statements),
            'issues': issues,
            'ok': not any(i == 'no statements' for i in issues),
        })
    return results


def migration_files() -> list[Path]:
    return sorted(MIGRATIONS_DIR.glob('*.sql'))


def psql_available() -> bool:
    return subprocess.run(['bash', '-lc', 'command -v psql >/dev/null 2>&1']).returncode == 0


def table_names() -> list[str]:
    rows = query_json(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'seo_os'
        ORDER BY table_name
        """
    )
    return [r['table_name'] for r in rows]


def looks_like_production_uri() -> bool:
    cfg = get_db_config()
    uri = cfg.uri or ''
    lowered = uri.lower()
    return any(token in lowered for token in ['zeabur', 'production', 'prod', 'amazonaws', 'render.com'])


def assert_not_production_unless_allowed() -> None:
    if looks_like_production_uri() and os.environ.get('SEO_OS_ALLOW_PRODUCTION') != 'I_UNDERSTAND':
        raise SeoOsDbError('Connection looks like production. Refusing write action without SEO_OS_ALLOW_PRODUCTION=I_UNDERSTAND')
