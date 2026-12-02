from pathlib import Path

import yaml

from agentos.api import app

Path("docs/openapi.yaml").write_text(
    yaml.safe_dump(app.openapi(), allow_unicode=True, sort_keys=False), encoding="utf-8"
)
