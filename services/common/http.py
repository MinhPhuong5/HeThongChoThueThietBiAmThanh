import httpx
from common.runtime import settings


def call(service: str, method: str, path: str, payload=None):
    # No database transaction may be open at the call site.
    url = getattr(settings, f'{service}_url') + path
    with httpx.Client(timeout=8, headers={'X-Service-Token': settings.internal_token}) as client:
        response = client.request(method, url, json=payload)
        response.raise_for_status()
        return response.json()
