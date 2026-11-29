"""Write the OpenAPI schema to docs/openapi.json.

    python -m app.export_openapi

`tests/test_api.py` fails while the committed file differs from the routes.
"""

import json
from pathlib import Path

from app.main import create_app

TARGET = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"


def main() -> None:
    spec = create_app().openapi()
    TARGET.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print("wrote", TARGET)


if __name__ == "__main__":
    main()
