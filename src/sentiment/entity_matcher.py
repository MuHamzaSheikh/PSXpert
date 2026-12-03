"""
PSXpert - Validated Financial Entity & Ticker Matcher (Issues #7, #10).
Dynamically loads all 506 PSX companies from `data/psx_companies_directory.csv`
combined with curated corporate aliases, enforces case-sensitive ticker matching
with an ambiguous-word disambiguation guard, and extracts ±1-sentence entity
contexts for Target-Specific Aspect-Based Sentiment Analysis (ABSA).
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd

# Curated high-precision corporate aliases & brand names mapped to canonical PSX symbols
COMPANY_ALIASES: Dict[str, List[str]] = {
    "OGDC": ["OGDCL", "OIL AND GAS DEVELOPMENT COMPANY", "OIL & GAS DEVELOPMENT COMPANY"],
    "PPL": ["PAKISTAN PETROLEUM LIMITED", "PAKISTAN PETROLEUM"],
    "MARI": ["MARI PETROLEUM", "MARI PETROLEUM COMPANY", "MARI ENERGIES"],
    "POL": ["PAKISTAN OILFIELDS LIMITED", "PAKISTAN OILFIELDS"],
    "PSO": ["PAKISTAN STATE OIL", "PAKISTAN STATE OIL COMPANY"],
    "SHEL": ["SHELL PAKISTAN", "SHELL PAKISTAN LIMITED", "WAFI ENERGY PAKISTAN"],
    "WAFI": ["WAFI ENERGY PAKISTAN", "WAFI ENERGY"],
    "APL": ["ATTOCK PETROLEUM", "ATTOCK PETROLEUM LIMITED"],
    "SNGP": ["SUI NORTHERN GAS PIPELINES", "SUI NORTHERN", "SNGPL"],
    "SSGC": ["SUI SOUTHERN GAS COMPANY", "SUI SOUTHERN"],
    "ATRL": ["ATTOCK REFINERY", "ATTOCK REFINERY LIMITED"],
    "NRL": ["NATIONAL REFINERY", "NATIONAL REFINERY LIMITED"],
    "PRL": ["PAKISTAN REFINERY", "PAKISTAN REFINERY LIMITED"],
    "CNERGY": ["CNERGYICO PK", "CNERGYICO", "BYCO PETROLEUM"],
    "MEBL": ["MEEZAN BANK", "MEEZAN BANK LIMITED"],
    "HBL": ["HABIB BANK", "HABIB BANK LIMITED"],
    "UBL": ["UNITED BANK", "UNITED BANK LIMITED"],
    "MCB": ["MCB BANK", "MCB BANK LIMITED", "MUSLIM COMMERCIAL BANK"],
    "NBP": ["NATIONAL BANK OF PAKISTAN"],
    "BAFL": ["BANK ALFALAH", "BANK ALFALAH LIMITED"],
    "BAHL": ["BANK AL HABIB", "BANK AL HABIB LIMITED"],
    "HMB": ["HABIB METROPOLITAN BANK", "HABIB METRO"],
    "BOP": ["BANK OF PUNJAB", "THE BANK OF PUNJAB"],
    "FABL": ["FAYSAL BANK", "FAYSAL BANK LIMITED"],
    "AKBL": ["ASKARI BANK", "ASKARI BANK LIMITED"],
    "LUCK": ["LUCKY CEMENT", "LUCKY CEMENT LIMITED"],
    "DGKC": ["D.G. KHAN CEMENT", "DG KHAN CEMENT"],
    "MLCF": ["MAPLE LEAF CEMENT"],
    "CHCC": ["CHERAT CEMENT", "CHERAT CEMENT COMPANY"],
    "FCCL": ["FAUJI CEMENT", "FAUJI CEMENT COMPANY"],
    "KOHC": ["KOHAT CEMENT", "KOHAT CEMENT COMPANY"],
    "PIOC": ["PIONEER CEMENT", "PIONEER CEMENT LIMITED"],
    "ENGRO": ["ENGRO CORPORATION", "ENGRO CORP", "ENGRO HOLDINGS"],
    "EFERT": ["ENGRO FERTILIZERS", "ENGRO FERTILIZER"],
    "FFC": ["FAUJI FERTILIZER COMPANY", "FAUJI FERTILIZER"],
    "FFBL": ["FAUJI FERTILIZER BIN QASIM"],
    "FATIMA": ["FATIMA FERTILIZER", "FATIMA FERTILIZER COMPANY"],
    "SYS": ["SYSTEMS LIMITED", "SYSTEMS LTD"],
    "TRG": ["TRG PAKISTAN", "TRG PAKISTAN LIMITED"],
    "NETSOL": ["NETSOL TECHNOLOGIES"],
    "AVN": ["AVANCEON", "AVANCEON LIMITED"],
    "PTC": ["PAKISTAN TELECOMMUNICATION COMPANY", "PTCL"],
    "WTL": ["WORLDCALL TELECOM"],
    "HUBC": ["HUB POWER COMPANY", "HUB POWER", "HUBCO"],
    "KEL": ["K-ELECTRIC", "KARACHI ELECTRIC"],
    "KAPCO": ["KOT ADDU POWER", "KOT ADDU POWER COMPANY"],
    "INDU": ["INDUS MOTOR COMPANY", "INDUS MOTOR", "TOYOTA PAKISTAN"],
    "PSMC": ["PAK SUZUKI MOTOR", "PAK SUZUKI"],
    "HCAR": ["HONDA ATLAS CARS", "HONDA ATLAS"],
    "MTL": ["MILLAT TRACTORS", "MILLAT TRACTORS LIMITED"],
    "SEARL": ["THE SEARLE COMPANY", "SEARLE COMPANY"],
    "ABOT": ["ABBOTT LABORATORIES PAKISTAN", "ABBOTT PAKISTAN"],
    "GLAXO": ["GLAXOSMITHKLINE PAKISTAN", "GSK PAKISTAN"],
    "EPCL": ["ENGRO POLYMER & CHEMICALS", "ENGRO POLYMER"],
    "LOTCHEM": ["LOTTE CHEMICAL PAKISTAN", "LOTTE CHEMICAL"],
    "NESTLE": ["NESTLE PAKISTAN", "NESTLE PAKISTAN LIMITED"],
    "UNITY": ["UNITY FOODS", "UNITY FOODS LIMITED"],
    "KSE100": ["KSE-100", "KSE 100", "KSE100 INDEX", "KSE-100 INDEX"],
    "PSX": ["PAKISTAN STOCK EXCHANGE", "KARACHI STOCK EXCHANGE"],
}

# Tickers that collide with common English words or acronyms — require explicit
# parenthetical/ticker formatting or full company name + financial context (Issue #7).
AMBIGUOUS_TICKERS: Set[str] = {
    "ALL", "AIR", "OIL", "GAS", "NET", "ICE", "SUI", "SILK", "PACE", "POWER",
    "IMAGE", "UNITY", "TREET", "TELE", "WAVES", "SHELL", "LUCK", "MARI",
    "POL", "PREMA", "LOADS", "FIRST", "NEXT", "HIGH", "TRUST", "GLOBAL",
    "CLASSIC", "SERVICE", "SHIELD", "SHARES", "GOLD", "CASH", "BOND",
    "FLYNG", "PECO", "SANA", "SAZEW", "FATIMA", "NESTLE", "SHEL", "SYS",
}

_FINANCIAL_CONTEXT_RE = re.compile(
    r"\b(?:psx|kse-?100|shares?|stocks?|dividends?|eps|profits?|loss(?:es)?|earnings|quarter(?:ly)?|fiscal|pkr|rs\.?|board|agm|egm|revenues?|margins?|payouts?|rally|slump|discovery|costs?|surged?|jumped|fell|gained|declined|market|cement|banking|petroleum)\b",
    re.IGNORECASE,
)

SECTOR_KEYWORDS: Dict[str, List[str]] = {
    "COMMERCIAL BANKS": ["BANK", "BANKS", "BANKING", "INTEREST RATE", "POLICY RATE", "SBP", "NPL", "ADVANCES", "DEPOSITS"],
    "OIL & GAS EXPLORATION": ["OIL", "GAS", "CRUDE", "OGDC", "PPL", "MARI", "WELL", "EXPLORATION", "DISCOVERY", "BARREL"],
    "OIL & GAS MARKETING": ["PSO", "SHEL", "PETROL", "DIESEL", "POL PRODUCTS", "OMC", "FUEL MARGIN"],
    "CEMENT": ["CEMENT", "CLINKER", "DISPATCHES", "CONSTRUCTION", "COAL PRICE"],
    "FERTILIZER": ["FERTILIZER", "UREA", "DAP", "GAS SUBSIDY", "FEEDSTOCK"],
    "POWER GENERATION": ["POWER", "ELECTRICITY", "ENERGY", "CIRCULAR DEBT", "TARIFF", "NEPRA", "IPPS"],
    "TECHNOLOGY & COMMUNICATION": ["TECH", "IT EXPORTS", "SOFTWARE", "FREELANCING", "DIGITAL", "TELECOM"],
    "REFINERY": ["REFINERY", "BRENT", "FURNACE OIL", "PETROLEUM REFINING"],
    "AUTOMOBILE": ["AUTOMOBILE", "AUTO", "CAR SALES", "TRACTOR", "PAMA", "CKD"],
    "TEXTILE": ["TEXTILE", "COTTON", "YARN", "GARMENTS", "EXPORT SUBSIDY"],
    "PHARMACEUTICAL": ["PHARMA", "PHARMACEUTICAL", "MEDICINE", "DRAP", "DRUG PRICE"],
}


class EntityMatcher:
    """High-precision PSX company/ticker linker with disambiguation and ABSA context extraction."""

    def __init__(self, directory_csv: Optional[str] = None) -> None:
        self.company_names: Dict[str, str] = {}
        self.company_sectors: Dict[str, str] = {}
        self.alias_patterns: Dict[str, re.Pattern[str]] = {}
        self.strict_ticker_patterns: Dict[str, re.Pattern[str]] = {}
        self.explicit_ticker_patterns: Dict[str, re.Pattern[str]] = {}

        self._load_universe(directory_csv)
        self._compile_patterns()

    def _load_universe(self, directory_csv: Optional[str]) -> None:
        default_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "data",
            "psx_companies_directory.csv",
        )
        csv_path = directory_csv or default_path
        if os.path.exists(csv_path):
            try:
                df = pd.read_csv(csv_path)
                for _, row in df.iterrows():
                    sym = str(row.get("symbol", "")).strip().upper()
                    name = str(row.get("name") or row.get("company_name") or "").strip()
                    sec = str(row.get("sectorName") or row.get("sector") or "").strip()
                    if sym and len(sym) >= 2:
                        self.company_names[sym] = name
                        if sec:
                            self.company_sectors[sym] = sec
            except Exception:
                pass

        for sym, aliases in COMPANY_ALIASES.items():
            self.company_names.setdefault(sym, aliases[0].title())

    def _compile_patterns(self) -> None:
        all_symbols = set(self.company_names.keys()) | set(COMPANY_ALIASES.keys())
        for sym in sorted(all_symbols):
            aliases = list(COMPANY_ALIASES.get(sym, []))
            full_name = self.company_names.get(sym, "")
            if full_name and len(full_name) >= 6:
                aliases.append(full_name)
                # Strip generic legal suffix only if remaining phrase has >= 2 words or >= 9 chars
                stripped = re.sub(
                    r"\b(?:limited|ltd\.?|pakistan|public|private|plc)\b",
                    "",
                    full_name,
                    flags=re.IGNORECASE,
                )
                stripped = re.sub(r"\s+", " ", stripped).strip(" .,-")
                if len(stripped) >= 9 or (len(stripped.split()) >= 2 and len(stripped) >= 7):
                    aliases.append(stripped)

            dedup_aliases = sorted({a.strip() for a in aliases if len(a.strip()) >= 4}, key=len, reverse=True)
            if dedup_aliases:
                self.alias_patterns[sym] = re.compile(
                    "|".join(rf"\b{re.escape(a)}\b" for a in dedup_aliases),
                    re.IGNORECASE,
                )

            # Strict uppercase ticker match (requires uppercase symbol tokens)
            if len(sym) >= 3:
                self.strict_ticker_patterns[sym] = re.compile(rf"(?<![A-Za-z0-9]){re.escape(sym)}(?![A-Za-z0-9])")
                # Explicit ticker citation like "(LUCK)", "PSX: LUCK", "LUCK:"
                self.explicit_ticker_patterns[sym] = re.compile(
                    rf"(?:\(\s*{re.escape(sym)}\s*\)|\bPSX\s*:\s*{re.escape(sym)}\b|^{re.escape(sym)}\s*:)"
                )

    def extract_companies(self, text: str) -> List[str]:
        """Extracts validated PSX tickers using legal/alias matching + disambiguated ticker rules."""
        if not text:
            return []

        has_fin_ctx = bool(_FINANCIAL_CONTEXT_RE.search(text))
        matched: List[str] = []

        for sym in sorted(self.company_names.keys()):
            alias_re = self.alias_patterns.get(sym)
            if alias_re and alias_re.search(text):
                matched.append(sym)
                continue

            exp_re = self.explicit_ticker_patterns.get(sym)
            if exp_re and exp_re.search(text):
                matched.append(sym)
                continue

            # For non-ambiguous tickers (>= 3 chars), require UPPERCASE token + financial context
            if sym not in AMBIGUOUS_TICKERS and has_fin_ctx:
                tick_re = self.strict_ticker_patterns.get(sym)
                if tick_re and tick_re.search(text):
                    matched.append(sym)

        return matched

    def extract_sectors(self, text: str) -> List[str]:
        """Identifies mentioned sectors via keywords and matched company sector metadata."""
        if not text:
            return []
        text_upper = text.upper()
        matched: Set[str] = set()
        for sector, keywords in SECTOR_KEYWORDS.items():
            for kw in keywords:
                if re.search(rf"\b{re.escape(kw)}\b", text_upper):
                    matched.add(sector)
                    break
        return sorted(matched)

    def extract_entity_contexts(self, text: str, symbols: List[str], window: int = 1) -> Dict[str, str]:
        """
        Extracts target-centered sentence windows (±`window` surrounding sentences)
        for each mentioned company to power Target-Specific Sentiment Analysis (Issue #10).
        """
        if not text or not symbols:
            return {}

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
        if not sentences:
            return {sym: text[:512] for sym in symbols}

        contexts: Dict[str, str] = {}
        for sym in symbols:
            alias_re = self.alias_patterns.get(sym)
            tick_re = self.strict_ticker_patterns.get(sym)
            hit_indices: Set[int] = set()

            for idx, sent in enumerate(sentences):
                if (alias_re and alias_re.search(sent)) or (tick_re and tick_re.search(sent)):
                    for j in range(max(0, idx - window), min(len(sentences), idx + window + 1)):
                        hit_indices.add(j)

            if hit_indices:
                ctx = " ".join(sentences[j] for j in sorted(hit_indices))
                contexts[sym] = ctx[:1200]
            else:
                contexts[sym] = sentences[0][:600]

        return contexts

    def get_company_name(self, symbol: str) -> str:
        return self.company_names.get(symbol.upper(), symbol.upper())
