from typing import Optional

import pyodbc

SERVER = "192.168.25.41\\SQLEXPRESS"
USERNAME = "jose.barbeito"
PASSWORD = "Jb#Lect2026!asp"
DATABASES = ["ASP", "Delta", "North"]

CONN_STR = (
    f"DRIVER={{ODBC Driver 18 for SQL Server}};"
    f"SERVER={SERVER};"
    f"UID={USERNAME};"
    f"PWD={PASSWORD};"
    f"TrustServerCertificate=yes;"
)


def connect(database: Optional[str] = None) -> pyodbc.Connection:
    cs = CONN_STR
    if database:
        cs += f"DATABASE={database};"
    return pyodbc.connect(cs)


def list_tables(conn: pyodbc.Connection) -> list[str]:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT TABLE_SCHEMA, TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
        "WHERE TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_SCHEMA, TABLE_NAME"
    )
    return [f"{row.TABLE_SCHEMA}.{row.TABLE_NAME}" for row in cursor.fetchall()]


def describe_table(conn: pyodbc.Connection, table_name: str) -> None:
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
    print(f"\n  Columns for {table_name}:")
    for row in cursor.fetchall():
        print(f"    {row.COLUMN_NAME:30s} {row.DATA_TYPE:15s} nullable={row.IS_NULLABLE}")


def main() -> None:
    print("Available ODBC drivers:")
    for d in pyodbc.drivers():
        print(f"  {d}")

    for db in DATABASES:
        print(f"\n{'='*60}")
        print(f"Database: {db}")
        print(f"{'='*60}")
        try:
            conn = connect(db)
            tables = list_tables(conn)
            print(f"Tables ({len(tables)}):")
            for t in tables:
                print(f"  {t}")
            conn.close()
        except Exception as e:
            print(f"  ERROR: {e}")


if __name__ == "__main__":
    main()
