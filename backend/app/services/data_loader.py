import hashlib
import json
import uuid
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

ALLOWED_EXTENSIONS = {".csv": "csv", ".xlsx": "xlsx", ".json": "json", ".txt": "txt", ".tsv": "tsv"}
MAX_ROWS_GUARD = 1_000_000
MAX_COLS_GUARD = 200


def _sanitize_columns(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = []
    seen: dict[str, int] = {}
    for idx, raw_name in enumerate(df.columns):
        name = str(raw_name).strip()
        if not name:
            name = f"column_{idx + 1}"
        count = seen.get(name, 0)
        seen[name] = count + 1
        if count > 0:
            name = f"{name}_{count + 1}"
        cleaned.append(name)
    df = df.copy()
    df.columns = cleaned
    return df


def _validate_dataframe_shape(df: pd.DataFrame) -> None:
    if df.empty or len(df.columns) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded dataset contains no rows or columns.",
        )
    if len(df) > MAX_ROWS_GUARD or len(df.columns) > MAX_COLS_GUARD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Dataset exceeds prototype limits "
                f"(max {MAX_ROWS_GUARD:,} rows and {MAX_COLS_GUARD} columns)."
            ),
        )


def list_excel_sheets(file_path: Path) -> list[str]:
    try:
        with pd.ExcelFile(file_path, engine="openpyxl") as excel:
            return list(excel.sheet_names)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to read Excel workbook: {type(exc).__name__}.",
        ) from exc


def load_all_excel_sheets(file_path: Path) -> dict[str, pd.DataFrame]:
    """Load every non-empty worksheet in an Excel workbook as sanitized DataFrames."""
    sheets = list_excel_sheets(file_path)
    loaded: dict[str, pd.DataFrame] = {}
    with pd.ExcelFile(file_path, engine="openpyxl") as excel:
        for name in sheets:
            try:
                df = pd.read_excel(excel, sheet_name=name)
                if not df.empty and len(df.columns) > 0:
                    loaded[name] = _sanitize_columns(df)
            except Exception:
                continue
    return loaded


def _read_delimited_text(file_path: Path) -> pd.DataFrame:
    """Load structured .txt/.tsv files by auto-detecting delimiter and optional header row."""
    import csv
    import re

    encoding = "utf-8-sig"
    try:
        sample = file_path.read_text(encoding=encoding)[:8192]
    except UnicodeDecodeError:
        encoding = "latin-1"
        sample = file_path.read_text(encoding=encoding)[:8192]

    if not sample.strip():
        raise pd.errors.EmptyDataError("Uploaded text file is empty.")

    first_line = next((ln for ln in sample.splitlines() if ln.strip()), "")
    # Prefer delimiter detection via csv.Sniffer, with simple frequency fallback
    sep = "\t"
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="\t,;|")
        sep = dialect.delimiter
    except csv.Error:
        counts = {d: first_line.count(d) for d in ("\t", ",", ";", "|")}
        best = max(counts, key=counts.get)
        if counts[best] > 0:
            sep = best

    first_row = next(csv.reader([first_line], delimiter=sep), [])
    # Detect headerless raw data (e.g. contains numbers, emails, dates, or currency tokens)
    data_token_re = re.compile(
        r"^\s*([-+]?\d+([.,]\d+)?|.*@.*\..*|\d{1,4}[/-]\d{1,2}[/-]\d{1,4}|(rs\.?|usd|eur|gbp|lkr|\$|£|€)\s*\d+)\s*$",
        re.IGNORECASE,
    )
    looks_headerless = bool(first_row) and any(
        bool(cell.strip()) and bool(data_token_re.match(cell.strip()))
        for cell in first_row
    )

    if looks_headerless:
        df = pd.read_csv(file_path, sep=sep, header=None, encoding=encoding)
        df.columns = [f"column_{i + 1}" for i in range(len(df.columns))]
    else:
        df = pd.read_csv(file_path, sep=sep, header=0, encoding=encoding)
    return df


def load_dataframe_from_file(
    file_path: Path,
    file_type: str,
    sheet_name: Optional[str] = None,
) -> tuple[pd.DataFrame, Optional[str]]:
    selected_sheet: Optional[str] = None
    try:
        if file_type == "csv":
            try:
                df = pd.read_csv(file_path, encoding="utf-8-sig")
            except UnicodeDecodeError:
                df = pd.read_csv(file_path, encoding="latin-1")
        elif file_type in {"txt", "tsv"}:
            df = _read_delimited_text(file_path)
        elif file_type == "xlsx":
            sheets = list_excel_sheets(file_path)
            if not sheets:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Excel workbook contains no worksheets.",
                )
            selected_sheet = sheet_name if sheet_name else sheets[0]
            if selected_sheet not in sheets:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Worksheet '{selected_sheet}' not found. Available: {', '.join(sheets)}.",
                )
            df = pd.read_excel(file_path, sheet_name=selected_sheet, engine="openpyxl")
        elif file_type == "json":
            raw = json.loads(file_path.read_text(encoding="utf-8"))
            if not isinstance(raw, list) or not raw or not all(isinstance(r, dict) for r in raw):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="JSON files must contain a non-empty array of flat objects.",
                )
            for row in raw[:100]:
                for val in row.values():
                    if isinstance(val, (dict, list)):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Nested JSON objects or arrays are not supported in the core prototype.",
                        )
            df = pd.DataFrame(raw)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file format. Only CSV, XLSX, JSON, TXT, and TSV are accepted.",
            )
    except HTTPException:
        raise
    except pd.errors.EmptyDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not parse the uploaded {file_type.upper()} file.",
        ) from exc

    df = _sanitize_columns(df)
    _validate_dataframe_shape(df)
    return df, selected_sheet


def save_original_upload(upload: UploadFile) -> tuple[Path, str, str, str]:
    """Validate extension and size, store under a random server filename, return (path, file_type, safe_name, sha256)."""
    settings = get_settings()
    raw_name = Path(upload.filename or "").name
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension. Allowed formats: .csv, .xlsx, .json, .txt, .tsv.",
        )
    file_type = ALLOWED_EXTENSIONS[ext]

    originals_dir = settings.upload_path / "originals"
    originals_dir.mkdir(parents=True, exist_ok=True)
    stored_path = originals_dir / f"{uuid.uuid4()}{ext}"

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    total = 0
    digest = hashlib.sha256()

    try:
        with stored_path.open("wb") as out:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    out.close()
                    stored_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds the {settings.MAX_UPLOAD_MB} MB upload limit.",
                    )
                digest.update(chunk)
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store uploaded file.",
        ) from exc

    if total == 0:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    return stored_path, file_type, raw_name or f"dataset{ext}", digest.hexdigest()


def write_version_snapshot(df: pd.DataFrame, dataset_id: str, version_number: int) -> Path:
    """Persist a working DataFrame as a Parquet snapshot for fast DuckDB querying and rollback."""
    settings = get_settings()
    versions_dir = settings.upload_path / "versions" / dataset_id
    versions_dir.mkdir(parents=True, exist_ok=True)
    out_path = versions_dir / f"v{version_number}.parquet"

    safe_df = df.copy()
    for col in safe_df.columns:
        if safe_df[col].dtype == "object":
            # Vectorized string conversion preserves None/NaN while avoiding slow Python row loops
            mask = safe_df[col].notna()
            converted = pd.Series([None] * len(safe_df), index=safe_df.index, dtype="string")
            if mask.any():
                converted.loc[mask] = safe_df.loc[mask, col].astype(str)
            safe_df[col] = converted
    safe_df.to_parquet(out_path, index=False)
    return out_path


def resolve_storage_path(stored_path: str | Path) -> Path:
    """Resolve a stored file path seamlessly across Windows local dev and Linux Docker.

    If the exact absolute path exists (e.g. same OS), return it immediately.
    Otherwise, map the relative path under `uploads/` into the current `UPLOAD_DIR`.
    """
    direct = Path(stored_path)
    if direct.exists():
        return direct

    normalised = str(stored_path).replace("\\", "/")
    marker = "/uploads/"
    if marker in normalised:
        rel = normalised.split(marker, 1)[1].lstrip("/")
        upload_root = get_settings().upload_path.resolve()
        candidate = (upload_root / rel).resolve()
        if candidate.is_relative_to(upload_root):
            return candidate

    return direct


def load_version_snapshot(snapshot_path: str | Path) -> pd.DataFrame:
    return pd.read_parquet(resolve_storage_path(snapshot_path))
