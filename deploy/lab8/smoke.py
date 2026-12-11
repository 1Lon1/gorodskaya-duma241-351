import json
import sys
from urllib.request import urlopen

base_url = sys.argv[1].rstrip("/")
expected = {
    "/api/ready": {"status": "ready", "database": "up"},
    "/api/deputies": list,
    "/api/meetings": list,
}
for path, shape in expected.items():
    with urlopen(base_url + path, timeout=7) as response:
        value = json.load(response)
        if (isinstance(shape, type) and not isinstance(value, shape)) or (
            not isinstance(shape, type) and value != shape
        ):
            raise SystemExit(f"Unexpected response from {path}")
        if not response.headers.get("X-Request-ID"):
            raise SystemExit(f"Request ID missing from {path}")
        print(f"{path} HTTP {response.status}")
