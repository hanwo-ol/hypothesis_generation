from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .errors import ContractError
from .util import canonical_json_bytes, sha256_bytes, utc_now


Fetcher = Callable[[str, float], bytes]


def _fetch(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "antigravity-research-harness/0.2 (literature verification)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise ContractError(f"Literature registry returned HTTP {response.status}")
            return response.read(2_000_001)
    except (urllib.error.URLError, TimeoutError) as error:
        raise ContractError(f"Literature registry request failed: {error}") from error


def verify_identifier(identifier_type: str, identifier: str, *, fetcher: Fetcher = _fetch, timeout: float = 10.0) -> dict[str, Any]:
    if identifier_type == "PMID":
        if not identifier.isdigit():
            raise ContractError("PMID must contain digits only")
        query = urllib.parse.urlencode({"db": "pubmed", "id": identifier, "retmode": "json", "tool": "antigravity_research_harness"})
        registry = "NCBI PubMed ESummary"
        url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?{query}"
        raw = fetcher(url, timeout)
        payload = json.loads(raw)
        record = payload.get("result", {}).get(identifier)
        if not isinstance(record, dict) or str(record.get("uid")) != identifier:
            raise ContractError(f"PMID was not found in PubMed: {identifier}")
        title = record.get("title")
    elif identifier_type == "DOI":
        normalized = identifier.strip().lower()
        if not normalized.startswith("10.") or "/" not in normalized:
            raise ContractError("DOI format is invalid")
        registry = "Crossref REST API v1"
        url = "https://api.crossref.org/v1/works/" + urllib.parse.quote(normalized, safe="")
        raw = fetcher(url, timeout)
        payload = json.loads(raw)
        record = payload.get("message", {})
        if str(record.get("DOI", "")).lower() != normalized:
            raise ContractError(f"DOI was not found in Crossref: {identifier}")
        titles = record.get("title") or []
        title = titles[0] if titles else None
        identifier = normalized
    else:
        raise ContractError(f"Unsupported literature identifier type: {identifier_type}")
    if len(raw) > 2_000_000:
        raise ContractError("Literature registry response exceeded 2 MB")
    return {
        "identifier_type": identifier_type,
        "identifier": identifier,
        "registry": registry,
        "registry_url": url,
        "title": title,
        "existence_verified": True,
        "verified_at": utc_now(),
        "response_sha256": sha256_bytes(raw),
    }


def verify_evidence_file(input_path: Path, output_path: Path, *, fetcher: Fetcher = _fetch) -> dict[str, Any]:
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    sources = payload.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ContractError("Literature evidence must contain a non-empty sources list")
    verified = []
    for source in sources:
        result = verify_identifier(source.get("identifier_type"), source.get("identifier"), fetcher=fetcher)
        merged = dict(source)
        merged.update(result)
        merged["verified"] = True
        merged["verification_method"] = "live_registry_lookup_v1"
        verified.append(merged)
    if output_path.exists():
        raise ContractError(f"Verified literature output already exists: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(canonical_json_bytes({"schema_version": "1.0.0", "sources": verified}))
    return {"status": "verified", "source_count": len(verified), "output_path": str(output_path)}
