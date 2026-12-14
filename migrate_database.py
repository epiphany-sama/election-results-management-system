import os
from decouple import config
from sqlalchemy import(
    create_engine, MetaData, Table, Column,
    Integer, BigInteger, SmallInteger, Numeric,
    Float, Boolean, Date, DateTime, Time,
    Text, String, LargeBinary, select)
from sqlalchemy.engine import URL, make_url

# Connect to MySQL

def clean_row(row):
    for key, value in row.items():
        if isinstance(value, str) and value.startswith('0000-00-00'):
            row[key] = None
    return row

mysql_url = URL.create(
    "mysql+pymysql",
    username=config("DB_USER"),
    password=config("DB_PASSWORD"),
    host=config("DB_HOST"),
    port=config("DB_PORT", cast=int),
    database=config("DB_NAME"),
)

mysql_engine = create_engine(mysql_url)

# Connect to Render PostgreSQL
pg_url = make_url(config("DATABASE_URL"))
if pg_url.drivername == "postgresql":
    pg_url = pg_url.set(drivername="postgresql+psycopg")

pg_engine = create_engine(pg_url)

# Read existing MySQL tables
source_metadata = MetaData()
source_metadata.reflect(bind=mysql_engine)

target_metadata = MetaData()

def convert_type(column_type):
    name = type(column_type).__name__.lower()

    if "bigint" in name:
        return BigInteger()
    if "tinyint" in name or "smallint" in name:
        return SmallInteger()
    if "integer" in name or name == "int":
        return Integer()
    if "decimal" in name or "numeric" in name:
        return Numeric()
    if "float" in name or "double" in name:
        return Float()
    if "boolean" in name:
        return Boolean()
    if "datetime" in name:
        return DateTime()
    if name == "date":
        return Date()
    if name == "time":
        return Time()
    if "binary" in name or "blob" in name:
        return LargeBinary()

    length = getattr(column_type, "length", None)
    return String(length) if length else Text()


# Recreate tables in PostgreSQL
for source_table in source_metadata.sorted_tables:
    columns = []

    for column in source_table.columns:
        columns.append(
            Column(
                column.name,
                convert_type(column.type),
                primary_key=column.primary_key,
                nullable=True,
                autoincrement=column.autoincrement,
            )
        )

    Table(source_table.name, target_metadata, *columns)

print("Recreating PostgreSQL tables...")
target_metadata.drop_all(pg_engine)
target_metadata.create_all(pg_engine)

# Copy records
with mysql_engine.connect() as source_conn:
    with pg_engine.begin() as target_conn:

        for source_table in source_metadata.sorted_tables:
            target_table = target_metadata.tables[source_table.name]

            print(f"Migrating {source_table.name}...")

            result = source_conn.execute(select(source_table))
            count = 0

            while True:
                rows = result.fetchmany(500)
                if not rows:
                    break


                cleaned_rows = [
                    clean_row(dict(row._mapping))
                    for row in rows
            ]

                target_conn.execute(
                    target_table.insert(),
                    cleaned_rows
            )

                count += len(rows)

            print(f"  {count} records copied.")

print("\nMigration completed.")