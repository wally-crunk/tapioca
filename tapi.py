#!/usr/bin/env python3
"""
Convenience shim to run Tapioca from a source checkout.
Usage: python tapi.py [--verify|--help|--config PATH]
"""

from tapioca.cli import main


if __name__ == "__main__":
    main()

