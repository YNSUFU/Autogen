def sqlservercon(
    action: str = "dump",  # "dump" = écrire le fichier ; "fetch" = retourner le JSON
    server: str = "localhost",
    database: str = "MEDCM",
    username: str = "admin",
    password: str = "pass word",
    table: str = "DIAG",
    output_dir: str = r"Output directory",
    filename: str = "ca.json"
) -> str:
    """
    """
    try:
        import os, json
        import pyodbc
    except Exception as e:
        return f"Error: missing dependency -> {e}"

    # Conn
    drivers = ["ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server"]
    conn = None
    last_err = None
    used_driver = None

    for drv in drivers:
        try:
            conn = pyodbc.connect(
                f"DRIVER={{{drv}}};SERVER={server};DATABASE={database};UID={username};PWD={password};"
                "TrustServerCertificate=yes;Encrypt=no",
                timeout=10,
            )
            used_driver = drv
            break
        except Exception as e:
            last_err = str(e)
            conn = None

    if conn is None:
        return f"Error: SQL Server connection failed. Last error: {last_err}"

    try:
        cur = conn.cursor()

        # Nomber of row
        try:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            rows_source = cur.fetchone()[0]
        except Exception as e:
            return f"Error: COUNT(*) failed on table '{table}': {e}"
        
        try:
            cur.execute(f"SELECT * FROM {table} FOR JSON PATH, INCLUDE_NULL_VALUES")
            rows = cur.fetchall()
            json_text = "".join(r[0] for r in rows) if rows else "[]"
        except Exception as e:
            return f"Error: FOR JSON query failed on table '{table}': {e}"

        # Eval
        try:
            parsed = json.loads(json_text) if json_text else []
            rows_json = len(parsed) if isinstance(parsed, list) else 0
        except Exception as e:
            return f"Error: Returned JSON not parsable: {e}"

        integrity_ok = (rows_source == rows_json)

        if action.lower() == "fetch":
            return json_text
        
        try:
            os.makedirs(output_dir, exist_ok=True)
            out_path = os.path.join(output_dir, filename)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(json_text)
        except Exception as e:
            return f"Error: writing file failed: {e}"

        return (
            "OK: JSON exported successfully\n"
            f"- file: {out_path}\n"
            f"- driver: {used_driver}\n"
            f"- rows_source (DB): {rows_source}\n"
            f"- rows_json (file): {rows_json}\n"
            f"- integrity_ok: {integrity_ok}"
        )

    except Exception as e:
        return f"Error: {e}"
    finally:
        try:
            conn.close()
        except Exception:
            pass