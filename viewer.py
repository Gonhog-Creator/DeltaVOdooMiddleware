from flask import Flask, render_template

from sql_connect import DATABASES, connect, list_tables

app = Flask(__name__)


def get_columns(conn, table_name: str):
    cursor = conn.cursor()
    schema, name = table_name.split(".", 1)
    cursor.execute(
        "SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, CHARACTER_MAXIMUM_LENGTH "
        "FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? "
        "ORDER BY ORDINAL_POSITION",
        schema,
        name,
    )
    return [
        {
            "name": row.COLUMN_NAME,
            "type": row.DATA_TYPE,
            "nullable": row.IS_NULLABLE,
            "max_length": row.CHARACTER_MAXIMUM_LENGTH,
        }
        for row in cursor.fetchall()
    ]


def get_row_count(conn, table_name: str) -> int:
    cursor = conn.cursor()
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    return cursor.fetchone()[0]


def get_rows(conn, table_name: str, limit: int = 100):
    cursor = conn.cursor()
    cursor.execute(f"SELECT TOP {limit} * FROM {table_name}")
    columns = [desc[0] for desc in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return columns, rows


@app.route("/")
def index():
    return render_template("index.html", databases=DATABASES)


@app.route("/db/<database>")
def database(database: str):
    if database not in DATABASES:
        return f"Unknown database: {database}", 404
    conn = connect(database)
    try:
        tables = list_tables(conn)
        table_counts = {t: get_row_count(conn, t) for t in tables}
    finally:
        conn.close()
    return render_template(
        "database.html",
        database=database,
        tables=tables,
        table_counts=table_counts,
    )


@app.route("/table/<database>/<schema>/<table_name>")
def table(database: str, schema: str, table_name: str):
    if database not in DATABASES:
        return f"Unknown database: {database}", 404
    full_name = f"{schema}.{table_name}"
    conn = connect(database)
    try:
        if full_name not in list_tables(conn):
            return f"Table not found: {full_name}", 404
        columns = get_columns(conn, full_name)
        data_columns, rows = get_rows(conn, full_name)
        total_rows = get_row_count(conn, full_name)
    finally:
        conn.close()
    return render_template(
        "table.html",
        database=database,
        table=full_name,
        columns=columns,
        data_columns=data_columns,
        rows=rows,
        total_rows=total_rows,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
