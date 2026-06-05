"""Query Dynatrace Metrics API using DT_ENVIRONMENT and DT_PLATFORM_TOKEN from .env

Prints HTTP status and a truncated JSON/text body for quick inspection.
"""
import os
import httpx
import json


def load_env(path='.env'):
    if not os.path.exists(path):
        return
    with open(path, 'r', encoding='utf-8') as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split('=', 1)
            if len(parts) != 2:
                continue
            name = parts[0].strip()
            val = parts[1].strip().strip('"')
            os.environ.setdefault(name, val)


def main():
    load_env()
    env = os.environ.get('DT_ENVIRONMENT')
    token = os.environ.get('DT_PLATFORM_TOKEN')
    if not env or not token:
        print('DT_ENVIRONMENT or DT_PLATFORM_TOKEN missing in environment')
        return

    # Example metric selector (change if you want a different metric)
    metric_selector = 'builtin:host.cpu.usage:avg'
    url = f"{env.rstrip('/')}/api/v2/metrics/query"
    headers = {"Authorization": f"Api-Token {token}", "Accept": "application/json"}
    params = {"metricSelector": metric_selector, "from": "-1h", "resolution": "Inf"}

    try:
        resp = httpx.get(url, headers=headers, params=params, timeout=30)
    except Exception as e:
        print('Request failed:', e)
        return

    print('HTTP', resp.status_code)
    content_type = resp.headers.get('content-type', '')
    if 'application/json' in content_type:
        try:
            j = resp.json()
            print(json.dumps(j, indent=2)[:4000])
        except Exception:
            print('Failed to parse JSON response')
            print(resp.text[:2000])
    else:
        print(resp.text[:2000])


if __name__ == '__main__':
    main()
