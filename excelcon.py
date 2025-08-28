def excelcon(
    excel_path: str = r"Excel path",
    output_dir: str = r"output directory",
    filename: str = "ga.json",
    sheet_name: str = "",  
    pretty: bool = True,
    ensure_ascii: bool = False,
    overwrite: bool = True
) -> str:
    """
    """
    try:
        import os, json
        from pathlib import Path
        import pandas as pd
    except Exception as e:
        return "Error: missing dependency -> " + str(e)

    in_path = Path(excel_path)
    if not in_path.exists():
        return "Error: input path not found -> " + str(excel_path)

    if in_path.is_dir():
        candidates = sorted(list(in_path.glob("*.xlsx")) + list(in_path.glob("*.xls")))
        if not candidates:
            return "Error: no Excel file found in directory"
        excel_file = candidates[0]
    else:
        excel_file = in_path

    read_kwargs = {"dtype": object}
    read_kwargs["sheet_name"] = None if sheet_name == "" else sheet_name
    try:
        try:
            data = pd.read_excel(excel_file, engine="openpyxl", **read_kwargs)
        except Exception:
            data = pd.read_excel(excel_file, **read_kwargs)
    except Exception as e:
        return "Error: read_excel failed -> " + str(e)

    def df_to_records(df):
        df = df.where(df.notna(), None)
        return df.to_dict(orient="records")

    if isinstance(data, dict):
        out_obj, total_src, total_json = {}, 0, 0
        for sname, df in data.items():
            recs = df_to_records(df)
            out_obj[str(sname)] = recs
            total_src += int(df.shape[0])
            total_json += int(len(recs))
        integrity_ok = (total_src == total_json)
        details = "rows_source_total=" + str(total_src) + ", rows_json_total=" + str(total_json)
    else:
        recs = df_to_records(data)
        out_obj = recs
        rows_source = int(data.shape[0])
        rows_json = int(len(recs))
        integrity_ok = (rows_source == rows_json)
        details = "rows_source=" + str(rows_source) + ", rows_json=" + str(rows_json)

    os.makedirs(output_dir, exist_ok=True)
    out_path = Path(output_dir) / filename
    if out_path.exists() and not overwrite:
        return "Error: file exists and overwrite=False -> " + str(out_path)

    try:
        with open(out_path, "w", encoding="utf-8") as f:
            if pretty:
                json.dump(out_obj, f, indent=2, ensure_ascii=ensure_ascii)
            else:
                json.dump(out_obj, f, ensure_ascii=ensure_ascii, separators=(",", ":"))
    except Exception as e:
        return "Error: writing JSON failed -> " + str(e)

    return (
        "OK: JSON created (readable)\n"
        + "- excel: " + str(excel_file) + "\n"
        + "- file : " + str(out_path) + "\n"
        + "- pretty/UTF8: " + str(pretty) + "/" + ("no-escape" if not ensure_ascii else "ascii-escaped") + "\n"
        + "- integrity_ok: " + str(integrity_ok) + "\n"
        + "- details: " + details
    )