"""Bounded requests to services required for an eligibility check."""
import requests


def get_json(url, **kwargs):
    response = requests.get(url, timeout=5, **kwargs)
    response.raise_for_status()
    return response.json()
