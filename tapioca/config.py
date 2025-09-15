"""
config.py - Simplified configuration model for Tapioca
"""

from pathlib import Path
from typing import Dict, Optional
from pydantic import BaseModel, Field
import sys

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib


class APIKeysConfig(BaseModel):
    ra_sungod_key: str = ""
    ptpimg_key: str = ""
    imgbb_key: str = ""
    discogs_key: str = ""


class TrackerConfig(BaseModel):
    name: str
    url: str
    api_key: str = ""


class TapiocaConfig(BaseModel):
    api_keys: APIKeysConfig = Field(default_factory=APIKeysConfig)
    trackers: Dict[str, TrackerConfig] = Field(default_factory=dict)
    config_path: Optional[Path] = None


def load_config(config_path: Path) -> TapiocaConfig:
    """Load configuration from TOML file"""
    
    if not config_path.exists():
        print(f"Configuration file not found: {config_path}")
        print("Please create config.toml with your API keys")
        sys.exit(1)
    
    try:
        with open(config_path, "rb") as f:
            config_data = tomllib.load(f)
            
        # Create config instance
        config = TapiocaConfig(
            api_keys=APIKeysConfig(**config_data.get("api_keys", {})),
            trackers={
                name: TrackerConfig(**tracker_data) 
                for name, tracker_data in config_data.get("trackers", {}).items()
            },
            config_path=config_path
        )
        
        return config
        
    except Exception as e:
        print(f"Error loading configuration: {e}")
        sys.exit(1)
