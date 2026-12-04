from sqlalchemy import inspect

EXPECTED_TABLES = {
    "book", "section", "item", "card", "user", "review", "review_log",
    "dictionary", "weekly_goal", "point_event", "user_streak",
}


def _unique_cols(insp, table):
    cols = [tuple(u["column_names"]) for u in insp.get_unique_constraints(table)]
    # unique indexes also count
    cols += [tuple(i["column_names"]) for i in insp.get_indexes(table) if i.get("unique")]
    return cols


def test_all_tables_present(migrated_schema):
    eng = migrated_schema
    insp = inspect(eng)
    tables = set(insp.get_table_names()) - {"alembic_version"}
    assert tables == EXPECTED_TABLES

    assert ("slug",) in _unique_cols(insp, "book")
    assert ("email",) in _unique_cols(insp, "user")
    assert ("user_id", "week_start") in _unique_cols(insp, "weekly_goal")
    assert insp.get_pk_constraint("review")["constrained_columns"] == ["user_id", "card_id"]
    assert insp.get_pk_constraint("user_streak")["constrained_columns"] == ["user_id"]
    assert insp.get_pk_constraint("dictionary")["constrained_columns"] == ["word"]
