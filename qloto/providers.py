from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


class ProviderError(RuntimeError):
    """Raised when a randomness provider cannot be reached or parsed."""


@dataclass(frozen=True)
class ProviderResult:
    provider_key: str
    provider_title: str
    source_url: str
    detail: str
    seed_bytes: bytes
    raw_preview: str


class RandomnessProvider:
    key: str
    title: str

    def fetch(self) -> ProviderResult:
        raise NotImplementedError

    @staticmethod
    def _fetch_json(url: str, timeout: float = 30.0) -> Any:
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "QLoto/0.1",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # ANU answers rate limiting (1 req/min) with a plain-text 500; show the body.
            body = exc.read().decode("utf-8", "replace").strip().splitlines() or [str(exc.reason)]
            host = urllib.parse.urlsplit(url).netloc
            raise ProviderError(f"HTTP {exc.code} from {host}: {body[0][:200]}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ProviderError(f"Failed to fetch {url}: {exc}") from exc

    @staticmethod
    def _canonical_seed(payload: Any) -> bytes:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(canonical).digest()


class AnuProvider(RandomnessProvider):
    key = "anu"
    title = "ANU Quantum Numbers"
    endpoint = "https://qrng.anu.edu.au/API/jsonI.php"

    def fetch(self) -> ProviderResult:
        query = urllib.parse.urlencode({"length": 512, "type": "uint16"})
        url = f"{self.endpoint}?{query}"
        payload = self._fetch_json(url)

        if not payload.get("success") or not isinstance(payload.get("data"), list):
            raise ProviderError("ANU response did not contain a successful data array.")

        numbers = payload["data"]
        seed_bytes = b"".join(int(value).to_bytes(2, byteorder="big", signed=False) for value in numbers)
        preview = ", ".join(str(value) for value in numbers[:8])
        return ProviderResult(
            provider_key=self.key,
            provider_title=self.title,
            source_url=url,
            detail=f"{len(numbers)} raw uint16 values from the ANU JSON API",
            seed_bytes=seed_bytes,
            raw_preview=preview,
        )


class CurbyProvider(RandomnessProvider):
    key = "curby"
    title = "CURBy"
    endpoint = "https://random.colorado.edu/api/curbyq/round/latest/result"

    def fetch(self) -> ProviderResult:
        payload = self._fetch_json(self.endpoint)
        seed = self._canonical_seed(payload)
        round_index = payload.get("data", {}).get("content", {}).get("index", "unknown")
        preview = json.dumps(payload.get("cid", {}), sort_keys=True)
        return ProviderResult(
            provider_key=self.key,
            provider_title=self.title,
            source_url=self.endpoint,
            detail=f"Latest auditable CURBy round payload (index {round_index}) hashed locally",
            seed_bytes=seed,
            raw_preview=preview,
        )


class NistBeaconProvider(RandomnessProvider):
    key = "nist"
    title = "NIST Beacon"
    endpoint = "https://beacon.nist.gov/beacon/2.0/pulse/last"

    def fetch(self) -> ProviderResult:
        payload = self._fetch_json(self.endpoint)
        seed = self._canonical_seed(payload)
        pulse = payload.get("pulse", {})
        pulse_index = pulse.get("pulseIndex", "unknown")
        time_stamp = pulse.get("timeStamp", "unknown")
        preview = json.dumps(
            {
                "pulseIndex": pulse_index,
                "timeStamp": time_stamp,
                "outputValue": pulse.get("outputValue", ""),
            },
            sort_keys=True,
        )
        return ProviderResult(
            provider_key=self.key,
            provider_title=self.title,
            source_url=self.endpoint,
            detail=f"Latest NIST pulse {pulse_index} at {time_stamp} hashed locally",
            seed_bytes=seed,
            raw_preview=preview,
        )


PROVIDERS: tuple[RandomnessProvider, ...] = (
    AnuProvider(),
    CurbyProvider(),
    NistBeaconProvider(),
)
