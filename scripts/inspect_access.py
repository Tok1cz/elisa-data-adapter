#!/usr/bin/env python3
"""
Inspect an Access .accdb over ODBC. No mirror, no heap, streams rows.

Requires 64-bit Python + 64-bit ACE driver:  pip install pyodbc
Relations need DAO (optional):               pip install pywin32

  python inspect_access.py "C:\\Synch\\Server DB.accdb" tables
  python inspect_access.py "C:\\Synch\\Server DB.accdb" schema
  python inspect_access.py "C:\\Synch\\Server DB.accdb" schema -t Patienten
  python inspect_access.py "C:\\Synch\\Server DB.accdb" rel
  python inspect_access.py "C:\\Synch\\Server DB.accdb" peek Patienten -n 10
  python inspect_access.py "C:\\Synch\\Server DB.accdb" sql "SELECT TOP 5 * FROM Patienten"
"""
import argparse
import sys

import pyodbc

BLOBS = {"LONGBINARY", "BINARY", "VARBINARY", "LONGCHAR"}


def connect(path):
    return pyodbc.connect(
        r"Driver={Microsoft Access Driver (*.mdb, *.accdb)};"
        f"DBQ={path};ReadOnly=1;"
    )


def user_tables(cn):
    return sorted(
        t.table_name
        for t in cn.cursor().tables(tableType="TABLE")
        if not t.table_name.startswith("MSys")
    )


def cmd_tables(cn, args):
    for t in user_tables(cn):
        try:
            n = cn.cursor().execute(f"SELECT COUNT(*) FROM [{t}]").fetchval()
        except pyodbc.Error:
            n = "?"
        print(f"{t:<40} {n:>10} rows")
    qs = sorted(t.table_name for t in cn.cursor().tables(tableType="VIEW"))
    if qs:
        print("\n-- saved queries --")
        print("\n".join(qs))


def cmd_schema(cn, args):
    for t in [args.table] if args.table else user_tables(cn):
        print(f"\n== {t}")
        try:
            pk = {p.column_name for p in cn.cursor().primaryKeys(table=t)}
        except pyodbc.Error:
            pk = set()
        for c in cn.cursor().columns(table=t):
            mark = "  <PK>" if c.column_name in pk else ""
            null = "" if c.nullable else "  NOT NULL"
            print(f"   {c.column_name:<32} {c.type_name}({c.column_size}){null}{mark}")


def cmd_rel(cn, args):
    """Access exposes relationships badly over ODBC; DAO reads them from the file."""
    try:
        for f in cn.cursor().foreignKeys(table=None):
            print(f"{f.fktable_name}.{f.fkcolumn_name} -> {f.pktable_name}.{f.pkcolumn_name}")
        return
    except pyodbc.Error:
        pass
    try:
        import win32com.client
    except ImportError:
        sys.exit("no FKs via ODBC; pip install pywin32 for the DAO fallback")
    db = win32com.client.Dispatch("DAO.DBEngine.120").OpenDatabase(args.path, False, True)
    for r in db.Relations:
        pairs = ", ".join(f"{f.Name}->{f.ForeignName}" for f in r.Fields)
        print(f"{r.Table:<30} -> {r.ForeignTable:<30} [{pairs}]")
    db.Close()


def cmd_peek(cn, args):
    cols = [
        c.column_name
        for c in cn.cursor().columns(table=args.table)
        if c.type_name.upper() not in BLOBS
    ]
    sel = ", ".join(f"[{c}]" for c in cols)
    rows = cn.cursor().execute(f"SELECT TOP {args.n} {sel} FROM [{args.table}]").fetchall()
    dump(cols, rows)


def cmd_sql(cn, args):
    cur = cn.cursor().execute(args.query)
    dump([d[0] for d in cur.description], cur.fetchall())


def dump(cols, rows):
    print(" | ".join(cols))
    print("-" * 80)
    for r in rows:
        print(" | ".join("NULL" if v is None else str(v)[:40] for v in r))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("path")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tables").set_defaults(fn=cmd_tables)
    s = sub.add_parser("schema"); s.add_argument("-t", "--table"); s.set_defaults(fn=cmd_schema)
    sub.add_parser("rel").set_defaults(fn=cmd_rel)
    s = sub.add_parser("peek"); s.add_argument("table"); s.add_argument("-n", type=int, default=5); s.set_defaults(fn=cmd_peek)
    s = sub.add_parser("sql"); s.add_argument("query"); s.set_defaults(fn=cmd_sql)
    args = p.parse_args()
    with connect(args.path) as cn:
        args.fn(cn, args)


if __name__ == "__main__":
    main()
