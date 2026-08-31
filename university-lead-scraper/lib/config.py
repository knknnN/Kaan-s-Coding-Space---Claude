"""Loads config.yaml and exposes keyword/title/role lookups."""
from pathlib import Path
import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


class Config:
    def __init__(self, path: str | None = None):
        cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
        with open(cfg_path, "r", encoding="utf-8") as f:
            self.data = yaml.safe_load(f) or {}

    @property
    def keywords_high(self) -> list[str]:
        kw = self.data.get("keywords", {})
        return [w.lower() for w in kw.get("tr", {}).get("high", [])] + \
               [w.lower() for w in kw.get("en", {}).get("high", [])]

    @property
    def keywords_medium(self) -> list[str]:
        kw = self.data.get("keywords", {})
        return [w.lower() for w in kw.get("tr", {}).get("medium", [])] + \
               [w.lower() for w in kw.get("en", {}).get("medium", [])]

    @property
    def skip_keywords(self) -> list[str]:
        return [w.lower() for w in self.data.get("skip_keywords", [])]

    @property
    def titles(self) -> list[str]:
        return self.data.get("titles", [])

    @property
    def priority_roles(self) -> dict[str, list[str]]:
        return self.data.get("priority_roles", {})

    def overrides_for(self, university: str) -> dict:
        return self.data.get("university_overrides", {}).get(university, {})
