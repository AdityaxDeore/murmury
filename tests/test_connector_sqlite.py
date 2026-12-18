from __future__ import annotations

import sqlite3

from copilot.connectors.sqlite import ROW_LIMIT, SqliteConnector


def _db(tmp_path):
    path = tmp_path / "shop.db"
    connection = sqlite3.connect(path)
    connection.execute("create table prices (item text, price real, stock integer, note text)")
    connection.executemany(
        "insert into prices values (?, ?, ?, ?)",
        [("widget", 9.5, 12, None), ("gadget", 1200.0, 0, "sold out")],
    )
    connection.commit()
    connection.close()
    return path


def _fetch(path, query, **extra):
    return SqliteConnector().fetch({"path": str(path), "query": query, **extra})[0]


def test_query_result_becomes_a_table(tmp_path):
    source = _fetch(_db(tmp_path), "select item, price, stock, note from prices order by item",
                    label="Current prices")
    assert source.name == "Current prices"
    assert source.warning is None
    assert source.text.splitlines() == [
        "item | price | stock | note",
        "gadget | 1,200 | 0 | sold out",
        "widget | 9.5 | 12 | NULL",
    ]


def test_database_is_opened_read_only(tmp_path):
    path = _db(tmp_path)
    source = _fetch(path, "update prices set price = 0")
    assert source.text == ""
    assert "readonly" in source.warning
    check = sqlite3.connect(path)
    assert check.execute("select price from prices where item = 'widget'").fetchone() == (9.5,)
    check.close()


def test_rows_above_the_limit_are_cut_with_a_warning(tmp_path):
    path = tmp_path / "many.db"
    connection = sqlite3.connect(path)
    connection.execute("create table numbers (n integer)")
    connection.executemany("insert into numbers values (?)", [(n,) for n in range(ROW_LIMIT + 5)])
    connection.commit()
    connection.close()
    source = _fetch(path, "select n from numbers order by n")
    assert len(source.text.splitlines()) == ROW_LIMIT + 1     # header + the rows shown
    assert str(ROW_LIMIT) in source.warning


def test_bad_query_and_missing_file_warn_instead_of_crashing(tmp_path):
    bad = _fetch(_db(tmp_path), "select nope from prices")
    assert bad.text == "" and "query failed" in bad.warning
    missing = _fetch(tmp_path / "gone.db", "select 1")
    assert missing.text == "" and "not found" in missing.warning
