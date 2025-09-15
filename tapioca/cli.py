#!/usr/bin/env python3
"""
cli.py - Entry point for TAPIOCA - Verify API Keys
"Tracker API, Officially Confirm Access"
"""

try:
    import asyncio
    import sys
    import argparse
    from pathlib import Path
    from rich.console import Console
    from rich.prompt import Prompt
    from rich.table import Table
    from typing import Optional
    import tapioca as pkg
    from .config import TapiocaConfig, load_config
    from .api_verification import verify_api_keys, API_SERVICES
except ImportError as e:
    print(f"Error: Missing required dependency: {e}")
    print("Please install required dependencies: pip install -r requirements.txt")
    sys.exit(1)

console = Console()

def redact_api_key(key: str) -> str:
    """Redact API key showing first 2 and last 2 characters"""
    if not key:
        return ""
    if len(key) <= 4:
        return "****"
    return f"{key[:2]}....{key[-2:]}"


def display_config_table(config: TapiocaConfig):
    """Display current API key configuration status"""
    # Show config file read status
    console.print(f"[cyan][INFO][/cyan] ✓ Read configuration file \"{config.config_path}\"... ok!")
    console.print(f"[cyan][INFO][/cyan] To edit configuration, modify config.toml directly.\n")

    console.print()
    
    table = Table(title="Current API Key Configuration")
    table.add_column("Service", style="cyan")
    table.add_column("Status", style="green")
    
    # Show configured keys
    api_keys = config.api_keys.model_dump()
    for service, key in api_keys.items():
        if key:
            status = f"✓ Configured = {redact_api_key(key)}"
        else:
            status = "✗ Not set"
        # Use consistent service names from API_SERVICES lookup
        display_name = API_SERVICES.get(service, (None, service.replace("_", " ").title()))[1]
        table.add_row(display_name, status)
        
    # Show tracker keys
    for tracker_name, tracker in config.trackers.items():
        if tracker.api_key:
            status = f"✓ Configured = {redact_api_key(tracker.api_key)}"
        else:
            status = "✗ Not set"
        table.add_row(f"{tracker_name.upper()} Tracker", status)
    
    console.print(table)
    

def main_menu(config: TapiocaConfig):
    """Main menu for Tapioca API Key Verifier"""
    
    console.clear()
    from rich.panel import Panel
    console.print(Panel("[bold blue]TAPIOCA - Verify API Keys[/bold blue]\nTracker API, Officially Confirm Access"))
    console.print()
    
    # Display configuration table on startup
    display_config_table(config)
    
    # Simple menu
    console.print("[V] Verify API Keys")
    console.print("[Q] Quit")
    console.print()
    
    choice = Prompt.ask("Choice", default="V").upper()
    
    if choice == "V":
        asyncio.run(verify_api_keys(config))
        console.print("[cyan][INFO][/cyan] Verification complete. Goodbye!")
    else:
        console.print("[cyan][INFO][/cyan] Goodbye!")


def show_help():
    """Display help information"""
    help_text = f"""
TAPIOCA - Verify API Keys v{getattr(pkg, '__version__', '0.0.0')}
"Tracker API, Officially Confirm Access"

USAGE:
    tapioca [OPTIONS]
    python -m tapioca [OPTIONS]

OPTIONS:
    -h, --help        Show this help message and exit
    -v, --verify      Verify keys and exit (non-interactive)
    -c, --config PATH Path to config.toml (file or directory)

CONFIGURATION:
    Config is only read from:
      1) --config PATH (file or directory)
      2) current working directory (./config.toml)
      3) source repo root (next to this package when running from a checkout)
    This tool intentionally avoids ~/.config or other global locations.
    Add API keys for:
    • Image Hosts: Ra.thesungod, PTPImg, ImgBB
    • Metadata: Discogs
    • Gazelle Trackers: RED, OPS
    Add/confirm the URLs for:
    • Gazelle Trackers: RED, OPS

EXIT CODES:
    0    Success (all configured keys valid)
    1    Failure (missing config, invalid keys, or error)
"""
    print(help_text)


def main():
    """Entry point"""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-h', '--help', action='store_true', help='Show help')
    parser.add_argument('-v', '--verify', action='store_true', help='Verify keys and exit')
    parser.add_argument('-c', '--config', metavar='PATH', help='Path to config.toml (file or directory)')
    
    try:
        args = parser.parse_args()
        
        if args.help:
            show_help()
            sys.exit(0)
            
        # Determine config file path according to strict policy:
        # 1) Explicit --config path if provided
        # 2) Current working directory
        # 3) Source repo root (when running from a checkout)

        def resolve_config_path(args_config: Optional[str]) -> Path:
            if args_config:
                p = Path(args_config).expanduser()
                if p.is_dir():
                    p = p / "config.toml"
                return p

            # CWD
            cwd_candidate = Path.cwd() / "config.toml"
            if cwd_candidate.exists():
                return cwd_candidate

            # Source repo root (parent of package dir) when running from source
            try:
                pkg_dir = Path(__file__).resolve().parent
                repo_root = pkg_dir.parent
                root_candidate = repo_root / "config.toml"
                # Only consider if it looks like a checkout
                if root_candidate.exists() and (
                    (repo_root / ".git").exists() or (repo_root / "pyproject.toml").exists()
                ):
                    return root_candidate
            except Exception:
                pass

            # Default to CWD path; load_config will handle missing file with a clear error
            return cwd_candidate

        config_path = resolve_config_path(args.config)
        
        # Load configuration (read-only)
        config = load_config(config_path)
        
        if args.verify:
            # Non-interactive verification
            console.print("[cyan][INFO][/cyan] Verifying API Keys...")
            result = asyncio.run(verify_api_keys(config))
            sys.exit(0 if result else 1)
        else:
            # Interactive menu
            main_menu(config)
            sys.exit(0)
        
    except KeyboardInterrupt:
        console.print("[cyan][INFO][/cyan] \nGoodbye!")
        sys.exit(0)
    except Exception as e:
        console.print(f"[red][ERROR][/red] Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
