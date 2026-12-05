"""Bounded requests to services required for an eligibility check."""
import requests


def get_json(url, **kwargs):
    timeout = kwargs.pop('timeout', 5)
    response = requests.get(url, timeout=timeout, **kwargs)
    response.raise_for_status()
    return response.json()
