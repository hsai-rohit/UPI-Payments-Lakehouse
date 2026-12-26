import psycopg


def test_can_write_and_read():
    # The PG* variables set in .devcontainer/docker-compose.yml supply the connection details.
    with psycopg.connect() as conn:
        conn.execute("CREATE TEMP TABLE setup_check (amount numeric(12, 2))")
        conn.execute("INSERT INTO setup_check VALUES (%s)", ("499.50",))
        row = conn.execute("SELECT amount::text FROM setup_check").fetchone()
    assert row == ("499.50",)
