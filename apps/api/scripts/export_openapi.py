"""Write the API's OpenAPI schema to a file (no DB or server needed).

.venv/bin/python -m scripts.export_openapi ../web/openapi.json
"""

import json
import sys
from pathlib import Path

from app.main import app


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
    out.write_text(json.dumps(app.openapi(), indent=2) + "\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
