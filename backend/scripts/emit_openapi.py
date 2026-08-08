"""Emit OpenAPI schema from the FastAPI application."""
import json
import sys

from voxora.main import app


def main(path: str = "openapi.json") -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(app.openapi(), f, indent=2, sort_keys=True)
    print(f"wrote {path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
