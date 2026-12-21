"""The call to Google's Address Validation api, kept out of the tool so each can be tested alone."""

import requests
from pydantic import JsonValue

TIMEOUT = 10
"""Seconds to wait for Google: less than the extension's timeout, so that the tool can explain a slow service."""


class ServiceError(Exception):
    """Google's api failed, or its response is not as expected."""


def validate_address(postal_address: dict[str, JsonValue], api_url: str, api_key: str) -> dict[str, JsonValue]:
    """
    Ask Google's Address Validation api about an address.

    :param postal_address: The address, as Google's ``PostalAddress``: ``addressLines``, and ``regionCode``,
        ``locality``, ``administrativeArea`` and ``postalCode`` where they are known.
    :param api_url: The api's ``validateAddress`` url.
    :param api_key: A Google Maps Platform API key.
    :returns: The response's ``result``: its ``verdict`` and its ``address``.
    :raises ServiceError: If the request fails, or the response has no result.
    """
    # the key goes in a header, not the url, so that it stays out of the logs of everything in between.
    headers = {"X-Goog-Api-Key": api_key}
    body = {"address": postal_address}
    try:
        response = requests.post(api_url, json=body, headers=headers, timeout=TIMEOUT)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as e:
        raise ServiceError(str(e)) from e
    result = data.get("result") if isinstance(data, dict) else None
    if not isinstance(result, dict):
        raise ServiceError("the response has no result")
    return result


__all__ = ["ServiceError", "validate_address"]
