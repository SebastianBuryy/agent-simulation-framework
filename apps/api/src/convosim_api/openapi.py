"""Writes the OpenAPI schema that the web client's types are generated from."""

import json
import sys
from pathlib import Path

from convosim_api.main import create_app


def main() -> None:
    schema = json.dumps(create_app().openapi(), indent=2)
    Path(sys.argv[1]).write_text(f"{schema}\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
