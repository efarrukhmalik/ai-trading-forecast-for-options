from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    data_connector: str = "demo_yahoo"
    commercial_provider_name: str = ""
    commercial_provider_api_key: str = ""
    commercial_provider_base_url: str = ""
    market_data_cache_dir: str = "data/market_cache"


def load_settings(settings_path: str | Path = "appsettings.json") -> AppSettings:
    """Load app settings from optional JSON plus environment overrides.

    No secrets are required for the default demo connector. Commercial users
    should provide licensed-provider credentials through environment variables
    or a private local config file that is not committed to Git.
    """

    values = {
        "data_connector": "demo_yahoo",
        "commercial_provider_name": "",
        "commercial_provider_api_key": "",
        "commercial_provider_base_url": "",
        "market_data_cache_dir": "data/market_cache",
    }
    path = Path(settings_path)
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                values.update({k: str(v) for k, v in loaded.items() if k in values})
        except Exception:
            pass

    env_file = Path(".env")
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, raw_value = stripped.split("=", 1)
            env_key = key.strip()
            env_value = raw_value.strip().strip('"').strip("'")
            if env_key and env_key not in os.environ:
                os.environ[env_key] = env_value

    env_map = {
        "DATA_CONNECTOR": "data_connector",
        "COMMERCIAL_PROVIDER_NAME": "commercial_provider_name",
        "COMMERCIAL_PROVIDER_API_KEY": "commercial_provider_api_key",
        "COMMERCIAL_PROVIDER_BASE_URL": "commercial_provider_base_url",
        "MARKET_DATA_CACHE_DIR": "market_data_cache_dir",
    }
    for env_key, field_name in env_map.items():
        env_value = os.getenv(env_key)
        if env_value is not None:
            values[field_name] = env_value
    return AppSettings(**values)
