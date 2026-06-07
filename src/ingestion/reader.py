"""
DataPipeline CLI — CSV Reader

Reads CSV files with chunked processing, auto-detects encoding and delimiter,
and produces IngestionMetadata on completion. Handles edge cases such as
empty files and malformed content with structured exceptions.
"""

from __future__ import annotations

import csv
import io
import time
from pathlib import Path
from typing import Iterator

import pandas as pd

from src.common.constants import DEFAULT_CHUNK_SIZE, MAX_SAMPLE_FAILURES
from src.common.exceptions import EmptyDatasetError, InvalidFileFormatError
from src.common.exceptions import FileNotFoundError as PipelineFileNotFoundError
from src.common.models import IngestionMetadata
from src.common.utils import duration_ms, hash_file, utc_now
from src.observability.logger import PipelineLogger


# ---------------------------------------------------------------------------
# Encoding & delimiter detection helpers
# ---------------------------------------------------------------------------

_CANDIDATE_ENCODINGS: list[str] = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]
_CANDIDATE_DELIMITERS: list[str] = [",", ";", "\t", "|"]


def _detect_encoding(file_path: Path) -> str:
    """Attempt to detect the file encoding by trying candidates in order.

    Args:
        file_path: Path to the CSV file.

    Returns:
        The first encoding that can successfully decode the first 64 KB of the file.

    Raises:
        InvalidFileFormatError: If no supported encoding can decode the file.
    """
    sample_size = 65_536  # 64 KB sample
    raw_bytes: bytes
    with open(file_path, "rb") as fh:
        raw_bytes = fh.read(sample_size)

    for encoding in _CANDIDATE_ENCODINGS:
        try:
            raw_bytes.decode(encoding)
            return encoding
        except (UnicodeDecodeError, LookupError):
            continue

    raise InvalidFileFormatError(
        str(file_path),
        reason=(
            f"File encoding could not be determined. Tried: {_CANDIDATE_ENCODINGS}. "
            "Ensure the file is encoded in UTF-8 or Latin-1."
        ),
    )


def _detect_delimiter(file_path: Path, encoding: str) -> str:
    """Detect the CSV delimiter using Python's csv.Sniffer on the first 8 KB.

    Falls back to comma if the sniffer cannot determine a delimiter.

    Args:
        file_path: Path to the CSV file.
        encoding: Encoding to use when reading the file sample.

    Returns:
        Detected delimiter character (e.g. ',' or ';').
    """
    sample_size = 8_192  # 8 KB sample
    try:
        with open(file_path, encoding=encoding, errors="replace") as fh:
            sample = fh.read(sample_size)

        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(sample, delimiters="".join(_CANDIDATE_DELIMITERS))
        return dialect.delimiter
    except csv.Error:
        # Fallback: count occurrences of each candidate delimiter in first line
        try:
            with open(file_path, encoding=encoding, errors="replace") as fh:
                first_line = fh.readline()
            counts = {d: first_line.count(d) for d in _CANDIDATE_DELIMITERS}
            return max(counts, key=lambda k: counts[k])
        except Exception:
            return ","


# ---------------------------------------------------------------------------
# CSVReader
# ---------------------------------------------------------------------------


class CSVReader:
    """Reads CSV files with chunked processing and auto-detection of encoding
    and delimiter.

    On the first call to :meth:`read_full` or :meth:`read_chunks`, the reader
    probes the file to determine its encoding and delimiter, then exposes the
    results through the :attr:`metadata` property.

    Args:
        file_path: Path to the CSV file to read.
        chunk_size: Number of rows to yield per chunk in :meth:`read_chunks`.
            Defaults to :data:`src.common.constants.DEFAULT_CHUNK_SIZE`.
        encoding: Explicit encoding to use. If ``None``, auto-detected.
        delimiter: Explicit delimiter to use. If ``None``, auto-detected.
        logger: Structured pipeline logger instance.
        correlation_id: Trace ID propagated through all log entries.

    Raises:
        PipelineFileNotFoundError: If the file does not exist.
        EmptyDatasetError: If the file contains no data rows.
        InvalidFileFormatError: If the file cannot be parsed as CSV.
    """

    def __init__(
        self,
        file_path: str | Path,
        *,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        encoding: str | None = None,
        delimiter: str | None = None,
        logger: PipelineLogger | None = None,
        correlation_id: str = "",
    ) -> None:
        self._path = Path(file_path)
        self._chunk_size = chunk_size
        self._explicit_encoding = encoding
        self._explicit_delimiter = delimiter
        self._logger = logger
        self._correlation_id = correlation_id

        # Populated after first read
        self._metadata: IngestionMetadata | None = None

        # Validate file existence eagerly
        if not self._path.exists():
            raise PipelineFileNotFoundError(str(self._path))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def metadata(self) -> IngestionMetadata | None:
        """Return ingestion metadata produced after the last read operation.

        Returns ``None`` if no read has been performed yet.
        """
        return self._metadata

    def read_full(self) -> pd.DataFrame:
        """Read the entire CSV file into a single DataFrame.

        Returns:
            A pandas DataFrame containing all data rows.

        Raises:
            EmptyDatasetError: If the file has no data rows.
            InvalidFileFormatError: If the CSV cannot be parsed.
        """
        start = utc_now()
        encoding, delimiter = self._resolve_encoding_delimiter()

        self._log_info(
            "Reading full CSV file",
            path=str(self._path),
            encoding=encoding,
            delimiter=repr(delimiter),
        )

        try:
            df = pd.read_csv(
                self._path,
                encoding=encoding,
                sep=delimiter,
                skip_blank_lines=True,
                on_bad_lines="warn",
                low_memory=False,
            )
        except pd.errors.EmptyDataError:
            raise EmptyDatasetError(str(self._path))
        except Exception as exc:
            raise InvalidFileFormatError(str(self._path), reason=str(exc)) from exc

        if df.empty:
            raise EmptyDatasetError(str(self._path))

        elapsed = duration_ms(start)
        self._metadata = self._build_metadata(df, encoding, delimiter, elapsed)

        self._log_info(
            "CSV read complete",
            rows=len(df),
            columns=len(df.columns),
            duration_ms=round(elapsed, 2),
        )
        return df

    def read_chunks(self) -> Iterator[pd.DataFrame]:
        """Yield DataFrame chunks of :attr:`chunk_size` rows.

        The reader streams through the file without loading it entirely into
        memory, making this suitable for large files.

        Yields:
            pandas DataFrames of up to ``chunk_size`` rows each.

        Raises:
            EmptyDatasetError: If the file has no data rows at all.
            InvalidFileFormatError: If the CSV cannot be parsed.
        """
        start = utc_now()
        encoding, delimiter = self._resolve_encoding_delimiter()

        self._log_info(
            "Starting chunked CSV read",
            path=str(self._path),
            chunk_size=self._chunk_size,
            encoding=encoding,
            delimiter=repr(delimiter),
        )

        total_rows = 0
        columns: list[str] = []

        try:
            reader = pd.read_csv(
                self._path,
                encoding=encoding,
                sep=delimiter,
                skip_blank_lines=True,
                on_bad_lines="warn",
                low_memory=False,
                chunksize=self._chunk_size,
                iterator=True,
            )

            for chunk_idx, chunk in enumerate(reader):
                if chunk.empty:
                    continue
                if not columns:
                    columns = list(chunk.columns)
                total_rows += len(chunk)
                self._log_info(
                    f"Yielding chunk {chunk_idx + 1}",
                    chunk_rows=len(chunk),
                    total_so_far=total_rows,
                )
                yield chunk

        except pd.errors.EmptyDataError:
            raise EmptyDatasetError(str(self._path))
        except Exception as exc:
            raise InvalidFileFormatError(str(self._path), reason=str(exc)) from exc

        if total_rows == 0:
            raise EmptyDatasetError(str(self._path))

        elapsed = duration_ms(start)

        # Build a lightweight metadata object after all chunks are consumed
        dummy_df = pd.DataFrame(columns=columns)
        meta = self._build_metadata(dummy_df, encoding, delimiter, elapsed)
        # Override row count with real count from streaming
        meta = IngestionMetadata(
            file_path=meta.file_path,
            file_name=meta.file_name,
            file_size_bytes=meta.file_size_bytes,
            file_hash=meta.file_hash,
            encoding=meta.encoding,
            delimiter=meta.delimiter,
            row_count=total_rows,
            column_count=len(columns),
            columns=columns,
            ingested_at=meta.ingested_at,
            duration_ms=elapsed,
            warnings=meta.warnings,
        )
        self._metadata = meta

        self._log_info(
            "Chunked CSV read complete",
            total_rows=total_rows,
            duration_ms=round(elapsed, 2),
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_encoding_delimiter(self) -> tuple[str, str]:
        """Determine encoding and delimiter, using explicit values when provided."""
        encoding = self._explicit_encoding or _detect_encoding(self._path)
        delimiter = self._explicit_delimiter or _detect_delimiter(self._path, encoding)
        return encoding, delimiter

    def _build_metadata(
        self,
        df: pd.DataFrame,
        encoding: str,
        delimiter: str,
        elapsed_ms: float,
    ) -> IngestionMetadata:
        """Construct an :class:`IngestionMetadata` from a loaded DataFrame.

        Args:
            df: The loaded (or representative) DataFrame.
            encoding: Encoding that was used to read the file.
            delimiter: Delimiter that was used to read the file.
            elapsed_ms: Duration of the read operation in milliseconds.

        Returns:
            Populated :class:`IngestionMetadata` instance.
        """
        file_size = self._path.stat().st_size
        file_hash = hash_file(self._path)
        columns = list(df.columns)
        warnings: list[str] = []

        if df.isnull().values.any():
            null_cols = df.columns[df.isnull().any()].tolist()
            warnings.append(f"Null values detected in columns: {null_cols}")

        return IngestionMetadata(
            file_path=str(self._path.resolve()),
            file_name=self._path.name,
            file_size_bytes=file_size,
            file_hash=file_hash,
            encoding=encoding,
            delimiter=delimiter,
            row_count=len(df),
            column_count=len(columns),
            columns=columns,
            ingested_at=utc_now(),
            duration_ms=elapsed_ms,
            warnings=warnings,
        )

    def _log_info(self, message: str, **kwargs: object) -> None:
        """Emit an INFO log if a logger is configured."""
        if self._logger:
            self._logger.info(
                message,
                correlation_id=self._correlation_id,
                **kwargs,
            )
