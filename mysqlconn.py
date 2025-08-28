def mysqlcon(
    action: str = "dump", 
    host: str = "localhost",
    port: int = 3306,
    database: str = "hrdc",
    user: str = "admin",
    password: str = "pass word",
    table: str = "hrdc",
    output_dir: str = r"Output_Directory",
    filename: str = "ca.json"
) -> str:
    """
    """
    try:
        import os, json, re
        import mysql.connector
    except Exception as e:
        return f"Error: missing dependency -> {e}"

    # Validation
    if not re.match(r"^[A-Za-z0-9_]+$", database):
        return f"Error: invalid database name: {database}"
    if not re.match(r"^[A-Za-z0-9_]+$", table):
        return f"Error: invalid table name: {table}"

    conn = None
    try:
        # Conn MySQL
        conn = mysql.connector.connect(
            host=host, port=port, database=database,
            user=user, password=password,
            charset="utf8mb4", use_pure=True
        )
        cur = conn.cursor()

        # Nomber of row
        try:
            cur.execute(f"SELECT COUNT(*) FROM `{database}`.`{table}`")
            rows_source = cur.fetchone()[0]
        except Exception as e:
            return f"Error: COUNT(*) failed on `{database}`.`{table}`: {e}"

     
        try:
            cur.execute(
                "SELECT COLUMN_NAME FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s "
                "ORDER BY ORDINAL_POSITION",
                (database, table)
            )
            cols = [r[0] for r in cur.fetchall()]
            if not cols:                
                json_text = "[]"
                rows_json = 0
                integrity_ok = (rows_source == rows_json)
                if action.lower() == "fetch":
                    return json_text
                os.makedirs(output_dir, exist_ok=True)
                out_path = os.path.join(output_dir, filename)
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(json_text)
                return (
                    "OK: JSON exported successfully\n"
                    f"- file: {out_path}\n"
                    f"- driver: mysql-connector-python\n"
                    f"- rows_source (DB): {rows_source}\n"
                    f"- rows_json (file): {rows_json}\n"
                    f"- integrity_ok: {integrity_ok}"
                )
        except Exception as e:
            return f"Error: failed to read columns for `{database}`.`{table}`: {e}"

        kv_pairs = []
        for c in cols:
            safe_key = c.replace("'", "''")  
            kv_pairs.append(f"'{safe_key}', `{c}`")
        json_sql = (
            "SELECT JSON_ARRAYAGG(JSON_OBJECT(" + ", ".join(kv_pairs) + ")) "
            f"FROM `{database}`.`{table}`"
        )

        try:
            cur.execute(json_sql)
            row = cur.fetchone()
            json_text = row[0] if row and row[0] is not None else "[]"
        except Exception as e:
            return f"Error: JSON export query failed on `{database}`.`{table}`: {e}"

        # eval
        try:
            parsed = json.loads(json_text) if json_text else []
            rows_json = len(parsed) if isinstance(parsed, list) else 0
        except Exception as e:
            return f"Error: Returned JSON not parsable: {e}"

        integrity_ok = (rows_source == rows_json)

        
        if action.lower() == "fetch":
            return json_text

        # dump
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
            f"- driver: mysql-connector-python\n"
            f"- rows_source (DB): {rows_source}\n"
            f"- rows_json (file): {rows_json}\n"
            f"- integrity_ok: {integrity_ok}"
        )

    except Exception as e:
        return f"Error: {e}"
    finally:
        try:
            if conn is not None and conn.is_connected():
                conn.close()
        except Exception:
            pass