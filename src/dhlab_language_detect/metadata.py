import functools
import threading

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

REQUEST_TIMEOUT = 30


# Transient errors (rate limiting, server errors, connection problems) are
# retried with exponential backoff. 404 is not retried: it means the id
# does not exist, and is handled as a normal outcome.
retry_strategy = Retry(
    total=5,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
    respect_retry_after_header=True,
)

_thread_local = threading.local()


def get_session() -> requests.Session:
    """One session per worker thread, since requests.Session is not guaranteed to be thread-safe"""
    if not hasattr(_thread_local, "session"):
        session = requests.Session()
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        _thread_local.session = session
    return _thread_local.session


@functools.cache
def fetch_urn(dhlabid: str) -> str | None:
    """Fetch urn for a dhlabid from the API. Returns None if the dhlabid is not found (404).

    Cached so the same book is only looked up once per process. Other errors
    are raised after retries, and functools.cache does not cache exceptions,
    so failed lookups are tried again on the next call.
    """
    r = get_session().get(
        f"https://api.nb.no/dhlab/id/{dhlabid}", timeout=REQUEST_TIMEOUT
    )
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()["urn"]["0"]


@functools.cache
def fetch_metadata(urn: str) -> dict | None:
    """Fetch the delivery fields from nb.no/items metadata. Returns None if the urn is not found (404).

    Cached and raises on other errors, like fetch_urn. Only the parsed
    fields are cached, not the full API response, to keep memory use low.
    """
    r = get_session().get(
        f"https://api.nb.no/catalog/v1/items/{urn}?fields=metadata",
        timeout=REQUEST_TIMEOUT,
    )
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return parse_metadata(r.json().get("metadata") or {})


def parse_metadata(nb_metadata: dict) -> dict:
    """Pick out the delivery fields from nb.no/items metadata"""
    return {
        "title": nb_metadata.get("title"),
        "year": (nb_metadata.get("originInfo") or {}).get("issued"),
        "library_languages": [x["code"] for x in nb_metadata.get("languages") or []],
        "names": [x.get("name") for x in nb_metadata.get("people", []) if "name" in x],
    }
