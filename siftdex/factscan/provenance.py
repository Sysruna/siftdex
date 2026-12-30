# SPDX-License-Identifier: Apache-2.0
"""5-Layer Media C2PA Provenance & IDN Homograph Domain Verification Matrix."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

_SOCIAL_CDN_HOSTS = (
    "pbs.twimg.com",
    "x.com",
    "twitter.com",
    "cdninstagram.com",
    "instagram.com",
    "fbcdn.net",
    "facebook.com",
    "threads.net",
)


def evaluate_media_and_domain_provenance(
    artifact_url: str,
    media_meta: dict[str, Any] | None,
    known_domains: dict[str, dict[str, str]],
) -> dict[str, Any]:
    warnings: list[str] = []
    meta = media_meta or {}
    host = (urlparse(str(artifact_url or "")).hostname or "").lower()

    # Check IDN Punycode / Cyrillic homograph / deceptive hyphenation lookalikes against Tier-0/1 packs
    spoof = False
    if host.startswith("xn--") or any(ord(ch) > 127 for ch in host):
        spoof = True
        warnings.append("idn_punycode_homograph_risk")
    for kdom in known_domains:
        if host != kdom and kdom.replace(".", "") in host.replace("-", "").replace(".", "") and not host.endswith(f".{kdom}"):
            spoof = True
            warnings.append(f"lookalike_domain:{kdom}")
            break

    raw_c2pa = str(meta.get("c2pa_state") or "missing").lower()
    ocsp_checked = bool(meta.get("ocsp_checked", False))
    reencoded_social = any(h in host or h == str(meta.get("platform_host") or "").lower() for h in _SOCIAL_CDN_HOSTS) or bool(meta.get("stripped_by_social"))

    if raw_c2pa == "tampered":
        status = "tampered"
        warnings.append("c2pa_manifest_hash_mismatch")
    elif raw_c2pa == "cert_untrusted_or_expired":
        status = "cert_untrusted_or_expired"
        if not ocsp_checked:
            warnings.append("ocsp_revocation_not_checked_warning")
    elif raw_c2pa == "valid":
        status = "valid"
        if not ocsp_checked:
            warnings.append("ocsp_check_recommended")
    elif raw_c2pa == "missing" and reencoded_social:
        # Never falsely flag social-stripped images as fabricated ("fake")!
        status = "provenance_likely_stripped_by_platform"
        warnings.append("social_platform_reencoding_strips_c2pa")
    else:
        status = "missing"

    return {
        "c2pa_status": status,
        "ocsp_checked": ocsp_checked,
        "domain_spoof_suspected": spoof,
        "warnings": warnings,
    }
