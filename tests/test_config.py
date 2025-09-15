from pathlib import Path

from tapioca.config import load_config


def test_load_config_happy_path(tmp_path: Path):
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        """
        [api_keys]
        discogs_key = "abc123"

        [trackers.red]
        name = "RED"
        url = "https://redacted.sh"
        api_key = "xyz"
        """
    )

    config = load_config(cfg)
    assert config.api_keys.discogs_key == "abc123"
    assert "red" in config.trackers
    assert config.trackers["red"].name == "RED"
    assert config.config_path == cfg

