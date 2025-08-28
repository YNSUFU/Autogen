def unify_medical_json(
    input_dir: str = r"input_directory",
    ca_file: str = "ca.json",      # SQL Server
    rdc_file: str = "rdc.json",    # MySQL
    ga_file: str = "ga.json",      # Excel
    output_filename: str = "unifiedMedicalData.json",
    overwrite: bool = True,
    current_year: int = 0       
) -> str:
    """ """
    import os, json, re, datetime
    from pathlib import Path

    # ---------- helpers ----------
    def norm_key(k: str) -> str:
        # lowercase 
        return re.sub(r"[^a-z0-9]", "", str(k).lower())

    # synonym
    syn = {
        "IDPATIENT": {"pcode","patientid","patient_id","id","idpatient","id_pat","idpat","id_patiente","idpatiente","code"},
        "COUNTRY": {"country","countrycode","country_code"},
        "AGE": {"age"},
        "DIAGNOSIS": {"disease","diagnosis","condition"},
        "TREATMENT": {"medication","treatment","drug"},
        "CONSULTATION_YEAR": {"consultationyear","visityear","yearofdiagnosis","year_of_diagnosis"},
        "STATUS": {"outcome","status"},
        # source to compute age
        "YEAR_OF_BIRTH": {"yearofbirth","year_of_birth","yob","annee_naissance","anneedenaissance","birthyear"},
        "DATE_OF_BIRTH": {"dateofbirth","date_of_birth","dob","birthdate","date_naissance","datenaissance"},
    }

    def to_int(x):
        try:
            
            return int(float(str(x).strip()))
        except Exception:
            return None

    def year_from_date(d):
        if d is None:
            return None
        s = str(d).strip()
        yi = to_int(s)
        if yi and 1900 <= yi <= 2100:
            return yi
        m = re.search(r"(19|20)\d{2}", s)
        if m:
            yi = to_int(m.group(0))
            if yi and 1900 <= yi <= 2100:
                return yi
        return None

    def now_year():
        return datetime.datetime.now().year

    def get_first(rec, candidate_norm_keys):
        for k, v in rec.items():
            if norm_key(k) in candidate_norm_keys:
                return v
        return None

    def as_records(obj):
        if isinstance(obj, list):
            return [x for x in obj if isinstance(x, dict)]
        if isinstance(obj, dict):
            out = []
            for v in obj.values():
                if isinstance(v, list):
                    out.extend([x for x in v if isinstance(x, dict)])
            if out:
                return out
            for v in obj.values():
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    return v
        return []

    def map_record(src):
        nk = {norm_key(k): v for k, v in src.items()}

        def pick(synset):
            for k_norm in synset:
                if k_norm in nk:
                    return nk[k_norm]
            return None

        idp = pick(syn["IDPATIENT"])
        country = normalize_country(pick(syn["COUNTRY"]))

        age_val = pick(syn["AGE"])
        age = to_int(age_val)

        # DIAGNOSIS / TREATMENT / STATUS
        diagnosis = pick(syn["DIAGNOSIS"])
        treatment = pick(syn["TREATMENT"])
        status = pick(syn["STATUS"])

        # CONSULTATION_YEAR
        cy_val = pick(syn["CONSULTATION_YEAR"])
        consultation_year = to_int(cy_val)
        if consultation_year is not None and not (1900 <= consultation_year <= 2100):
            consultation_year = None

        computed_age = False
        if age is None or age < 0 or age > 120:
            
            yob = to_int(pick(syn["YEAR_OF_BIRTH"]))
            if yob is None:
                yob = year_from_date(pick(syn["DATE_OF_BIRTH"]))
            
            if yob:
                base_year = consultation_year if consultation_year else (current_year or now_year())
                age_candidate = base_year - yob
                if 0 <= age_candidate <= 120:
                    age = age_candidate
                    computed_age = True
                else:
                    age = None

        def clean_str(x):
            if x is None:
                return None
            s = str(x)
            s = s.strip()
            return s if s != "" else None

        idp = clean_str(idp)
        country = clean_str(country)
        diagnosis = clean_str(diagnosis)
        treatment = clean_str(treatment)
        status = clean_str(status)

        rec = {
            "IDPATIENT": idp,
            "COUNTRY": country,
            "AGE": age if (age is not None and 0 <= age <= 120) else None,
            "DIAGNOSIS": diagnosis,
            "TREATMENT": treatment,
            "CONSULTATION_YEAR": consultation_year,
            "STATUS": status,
        }
        return rec, computed_age

    def completeness_score(rec):
        cnt = 0
        for k in ["IDPATIENT","COUNTRY","AGE","DIAGNOSIS","TREATMENT","CONSULTATION_YEAR","STATUS"]:
            v = rec.get(k, None)
            if v is not None and str(v).strip() != "":
                cnt += 1
        return cnt

    base = Path(input_dir)
    ca_path  = base / ca_file
    rdc_path = base / rdc_file
    ga_path  = base / ga_file

    if not ca_path.exists():
        return f"Error: missing file -> {ca_path}"
    if not rdc_path.exists():
        return f"Error: missing file -> {rdc_path}"
    if not ga_path.exists():
        return f"Error: missing file -> {ga_path}"

    def load_json(p: Path):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            return {"__error__": str(e)}

    ca_obj  = load_json(ca_path)
    rdc_obj = load_json(rdc_path)
    ga_obj  = load_json(ga_path)

    if "__error__" in ca_obj:
        return f"Error: cannot read {ca_path}: {ca_obj['__error__']}"
    if "__error__" in rdc_obj:
        return f"Error: cannot read {rdc_path}: {rdc_obj['__error__']}"
    if "__error__" in ga_obj:
        return f"Error: cannot read {ga_path}: {ga_obj['__error__']}"

    ca_records  = as_records(ca_obj)
    rdc_records = as_records(rdc_obj)
    ga_records  = as_records(ga_obj)

    N_ca  = len(ca_records)
    N_rdc = len(rdc_records)
    N_ga  = len(ga_records)
    N_in  = N_ca + N_rdc + N_ga

    unified = []
    computed_age_count = 0

    src_tagged = (
        [("ca", r) for r in ca_records] +
        [("rdc", r) for r in rdc_records] +
        [("ga", r) for r in ga_records]
    )

    for _, rec in src_tagged:
        mapped, was_computed = map_record(rec)
        if was_computed:
            computed_age_count += 1
        unified.append(mapped)

    deduped = {}
    conflicts = 0
    for rec in unified:
        key = (
            rec.get("IDPATIENT"),
            rec.get("COUNTRY"),
            rec.get("DIAGNOSIS"),
            rec.get("CONSULTATION_YEAR"),
        )
        if key not in deduped:
            deduped[key] = rec
        else:
      
            old = deduped[key]
            if completeness_score(rec) > completeness_score(old):
               
                diff = False
                for k in ["AGE","TREATMENT","STATUS"]:
                    ov = old.get(k)
                    nv = rec.get(k)
                    if ov is not None and nv is not None and str(ov).strip() != str(nv).strip():
                        diff = True
                        break
                if diff:
                    conflicts += 1
                deduped[key] = rec

    out_list = list(deduped.values())
    N_out = len(out_list)
    removed_dups = len(unified) - N_out

    out_path = base / output_filename
    if out_path.exists() and not overwrite:
        return f"Error: output exists and overwrite=False -> {out_path}"

    try:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out_list, f, indent=2, ensure_ascii=False)
    except Exception as e:
        return f"Error: writing output failed -> {e}"

    from collections import Counter
    country_dist = Counter([r.get("COUNTRY") for r in out_list if r.get("COUNTRY")])

    pct_age_computed = (100.0 * computed_age_count / len(unified)) if unified else 0.0

    report = []
    report.append("OK: Unified JSON created successfully")
    report.append(f"- output_file         : {out_path}")
    report.append(f"- inputs              : ca={N_ca}, rdc={N_rdc}, ga={N_ga}, total_in={N_in}")
    report.append(f"- unified_out         : {N_out}")
    report.append(f"- duplicates_removed  : {removed_dups}")
    report.append(f"- conflicts_resolved  : {conflicts}")
    report.append(f"- age_computed_pct    : {pct_age_computed:.2f}%")
    if country_dist:
        topc = ", ".join([f"{k}:{v}" for k, v in country_dist.most_common(5)])
        report.append(f"- country_distribution: {topc}")
    return "\n".join(report)
