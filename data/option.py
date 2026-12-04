
from __future__ import annotations

import logging
import threading
import time

from datetime import datetime, timezone
from urllib.parse import quote

import jdatetime
import pandas as pd
import requests

from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class TSETMCError(RuntimeError):
    """Base exception for TSETMC engine errors."""


class DataQualityError(TSETMCError):
    """Raised when received market data fails validation."""


class TSETMCOptionEngine:

    BASE_URL = "https://cdn.tsetmc.com/api"

    def __init__(
        self,
        timeout=(5, 20),
        max_retries=4,
        min_request_interval=0.25,
        symbol_cache_ttl=3600,
    ):
        self.timeout = timeout
        self.min_request_interval = min_request_interval
        self.symbol_cache_ttl = symbol_cache_ttl

        self.logger = logging.getLogger("TSETMCOptionEngine")

        self.session = requests.Session()

        self.session.headers.update({
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json, text/plain, */*",
            "Connection": "keep-alive",
        })

        retry = Retry(
            total=max_retries,
            connect=max_retries,
            read=max_retries,
            status=max_retries,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset(["GET"]),
            respect_retry_after_header=True,
            raise_on_status=False,
        )

        adapter = HTTPAdapter(
            max_retries=retry,
            pool_connections=10,
            pool_maxsize=10,
        )

        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

        self._request_lock = threading.Lock()
        self._last_request_at = 0.0

        self._symbol_cache = {}

    # --------------------------------------------------
    # HTTP LAYER
    # --------------------------------------------------

    def _get_json(self, url, expected_key):

        try:
            # Serialize requests and respect minimum interval.
            with self._request_lock:

                elapsed = time.monotonic() - self._last_request_at

                delay = self.min_request_interval - elapsed

                if delay > 0:
                    time.sleep(delay)

                self._last_request_at = time.monotonic()

                response = self.session.get(
                    url,
                    timeout=self.timeout,
                )

            response.raise_for_status()

            try:
                payload = response.json()

            except ValueError as exc:
                raise TSETMCError(
                    f"Invalid JSON response: {response.text[:200]}"
                ) from exc

            if not isinstance(payload, dict):
                raise TSETMCError(
                    "Unexpected API response type."
                )

            if expected_key not in payload:
                raise TSETMCError(
                    f"Missing API key: {expected_key}. "
                    f"Available keys: {list(payload.keys())}"
                )

            return payload[expected_key]

        except requests.RequestException as exc:

            self.logger.exception("API request failed")

            raise TSETMCError(
                f"Request failed: {url}"
            ) from exc

    # --------------------------------------------------
    # ID NORMALIZATION
    # --------------------------------------------------

    @staticmethod
    def _normalize_id(value):

        if value is None or pd.isna(value):
            return pd.NA

        # Protect integer IDs from scientific notation.
        if isinstance(value, float) and value.is_integer():
            return str(int(value))

        return str(value).strip()

    # --------------------------------------------------
    # SYMBOL SEARCH
    # --------------------------------------------------

    def get_inscode(self, name):

        cached = self._symbol_cache.get(name)

        if cached is not None:

            cached_at, cached_code = cached

            if (
                time.monotonic() - cached_at
                < self.symbol_cache_ttl
            ):
                return cached_code

        url = (
            f"{self.BASE_URL}/Instrument/"
            f"GetInstrumentSearch/{quote(name, safe='')}"
        )

        records = self._get_json(
            url,
            "instrumentSearch",
        )

        if not isinstance(records, list) or not records:
            raise TSETMCError(
                f"Symbol not found: {name}"
            )

        search_df = pd.DataFrame(records, dtype=object)

        required = {"lVal18AFC", "insCode"}

        if not required.issubset(search_df.columns):
            raise DataQualityError(
                f"Unexpected instrument search schema. "
                f"Columns: {search_df.columns.tolist()}"
            )

        search_df["insCode"] = (
            search_df["insCode"].map(self._normalize_id)
        )

        matches = search_df.loc[
            search_df["lVal18AFC"].astype("string").str.strip()
            == name.strip(),
            ["insCode", "lVal30"]
        ]

        codes = matches["insCode"].dropna().unique()

        if len(codes) == 0:
            raise TSETMCError(
                f"Exact symbol match not found: {name}"
            )

        if len(codes) > 1:
            raise TSETMCError(
                f"Ambiguous symbol {name}. "
                f"Multiple instrument codes: {codes.tolist()}"
            )

        inscode = codes[0]

        if self.symbol_cache_ttl > 0:
            self._symbol_cache[name] = (
                time.monotonic(),
                inscode,
            )

        return inscode

    # --------------------------------------------------
    # OPTION MARKET WATCH
    # --------------------------------------------------

    def option_all(self):

        frames = []

        for market_id in (1, 2):

            url = (
                f"{self.BASE_URL}/Instrument/"
                f"GetInstrumentOptionMarketWatch/{market_id}"
            )

            records = self._get_json(
                url,
                "instrumentOptMarketWatch",
            )

            if not isinstance(records, list):
                raise DataQualityError(
                    f"Unexpected option market watch response "
                    f"for market {market_id}"
                )

            if not records:
                self.logger.warning(
                    "Option market watch returned no rows: %s",
                    market_id,
                )
                continue

            frame = pd.DataFrame(records, dtype=object)

            # Preserve long instrument identifiers as strings.
            for col in frame.columns:

                if "insCode" in col:
                    frame[col] = (
                        frame[col]
                        .map(self._normalize_id)
                        .astype("string")
                    )

            frame["_source_market_id"] = market_id

            frames.append(frame)

        if not frames:
            raise DataQualityError(
                "Both option market watch endpoints returned "
                "empty data."
            )

        df = pd.concat(
            frames,
            ignore_index=True,
            sort=False,
        )

        required_columns = {
            "uaInsCode",
            "lVal30_C",
            "lVal30_P",
        }

        missing = required_columns - set(df.columns)

        if missing:
            raise DataQualityError(
                f"Required columns missing: {sorted(missing)}"
            )

        df["uaInsCode"] = (
            df["uaInsCode"]
            .map(self._normalize_id)
            .astype("string")
        )

        self.logger.info(
            "Downloaded %s option rows.",
            len(df),
        )

        return df

    # --------------------------------------------------
    # JALALI DATE CONVERSION
    # --------------------------------------------------

    @staticmethod
    def jalali_to_gregorian(date):

        if pd.isna(date) or not str(date).strip():
            return pd.NaT

        try:
            year, month, day = map(
                int,
                str(date).strip().split("/")
            )

            gregorian_date = jdatetime.date(
                year,
                month,
                day,
            ).togregorian()

            return pd.Timestamp(gregorian_date)

        except (ValueError, TypeError) as exc:

            raise DataQualityError(
                f"Invalid Jalali date: {date}"
            ) from exc

    # --------------------------------------------------
    # CONTRACT PARSER
    # --------------------------------------------------

    @staticmethod
    def _parse_contract_column(df, source_col, suffix):

        if source_col not in df.columns:
            raise DataQualityError(
                f"Missing contract column: {source_col}"
            )

        parsed = (
            df[source_col]
            .astype("string")
            .str.strip()
            .str.rsplit("-", n=2, expand=True)
            .reindex(columns=[0, 1, 2])
        )

        parsed.columns = [
            f"contract_type_{suffix}",
            f"strike_text_{suffix}",
            f"expiry_jalali_{suffix}",
        ]

        for col in parsed.columns:
            df[col] = parsed[col].astype("string").str.strip()

        strike_col = f"strike_{suffix}"
        expiry_col = f"expiry_{suffix}"

        df[strike_col] = pd.to_numeric(
            df[f"strike_text_{suffix}"],
            errors="coerce",
        )

        df[expiry_col] = df[
            f"expiry_jalali_{suffix}"
        ].apply(
            TSETMCOptionEngine.jalali_to_gregorian
        )

        return df

    # --------------------------------------------------
    # DATA QUALITY REPORT
    # --------------------------------------------------

    @staticmethod
    def _build_quality_report(df):

        complete_key = (
            df["expiry_date"].notna()
            & df["strike_price"].notna()
        )

        duplicate_mask = pd.Series(
            False,
            index=df.index,
        )

        duplicate_mask.loc[complete_key] = (
            df.loc[complete_key]
            .duplicated(
                ["expiry_date", "strike_price"],
                keep=False,
            )
        )

        return {
            "rows": len(df),

            "missing_expiry": int(
                df["expiry_date"].isna().sum()
            ),

            "missing_strike": int(
                df["strike_price"].isna().sum()
            ),

            "strike_mismatches": int(
                df["strike_mismatch"].sum()
            ),

            "expiry_mismatches": int(
                df["expiry_mismatch"].sum()
            ),

            "duplicate_contract_rows": int(
                duplicate_mask.sum()
            ),
        }

    # --------------------------------------------------
    # MAIN OPTIONS ENGINE
    # --------------------------------------------------

    def option_contracts(self, name):

        self.logger.info(
            "Starting option chain: %s",
            name,
        )

        # 1. Get underlying instrument code.
        inscode = self.get_inscode(name)

        # 2. Download option market watch.
        market_df = self.option_all()

        # 3. Filter underlying instrument.
        mask = market_df["uaInsCode"].eq(inscode).fillna(False)

        df = market_df.loc[mask].copy()

        if df.empty:
            raise DataQualityError(
                f"No options found for {name}. "
                f"Underlying insCode: {inscode}. "
                f"Downloaded rows: {len(market_df)}"
            )

        # 4. Parse call and put contracts.
        df = self._parse_contract_column(
            df,
            "lVal30_C",
            "c",
        )

        df = self._parse_contract_column(
            df,
            "lVal30_P",
            "p",
        )

        # 5. Validate call/put strike consistency.
        both_strikes = (
            df["strike_c"].notna()
            & df["strike_p"].notna()
        )

        df["strike_mismatch"] = False

        df.loc[both_strikes, "strike_mismatch"] = (
            df.loc[both_strikes, "strike_c"]
            != df.loc[both_strikes, "strike_p"]
        )

        # 6. Validate expiration consistency.
        both_expiries = (
            df["expiry_c"].notna()
            & df["expiry_p"].notna()
        )

        df["expiry_mismatch"] = False

        df.loc[both_expiries, "expiry_mismatch"] = (
            df.loc[both_expiries, "expiry_c"]
            != df.loc[both_expiries, "expiry_p"]
        )

        # 7. Build standardized fields.
        df["strike_price"] = (
            df["strike_c"].combine_first(df["strike_p"])
        )

        df["expiry_date"] = (
            df["expiry_c"].combine_first(df["expiry_p"])
        )

        df["underlying_symbol"] = name
        df["underlying_inscode"] = inscode

        df["snapshot_fetched_at_utc"] = (
            datetime.now(timezone.utc).isoformat()
        )

        # 8. Stable chronological sorting.
        df = df.sort_values(
            by=[
                "expiry_date",
                "strike_price",
            ],
            ascending=[
                True,
                True,
            ],
            na_position="last",
            kind="mergesort",
        ).reset_index(drop=True)

        # 9. Generate data quality report.
        quality_report = self._build_quality_report(df)

        df.attrs["quality_report"] = quality_report

        self.logger.info(
            "Option chain completed. Quality report: %s",
            quality_report,
        )

        return df

    # --------------------------------------------------
    # RESOURCE MANAGEMENT
    # --------------------------------------------------

    def close(self):
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


# ======================================================
# PUBLIC INTERFACE
# ======================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

if __name__ == "__main__":

    with TSETMCOptionEngine() as engine:

        chain = engine.option_contracts("اهرم")

        print(
            chain.head(20).to_string(index=False)
        )

        print("\nDATA QUALITY REPORT")

        print(
            chain.attrs["quality_report"]
        )
