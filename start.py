#!/usr/bin/env python3
"""
Luma DealFlow — One-Command Startup
Just run: python start.py
"""

import os
import sys
import subprocess
from pathlib import Path


def check_env():
    """Check if .env file exists."""
    if not Path(".env").exists():
        print("=" * 60)
        print("  First time setup — creating .env from template...")
        print("=" * 60)
        if Path(".env.example").exists():
            subprocess.run(["cp", ".env.example", ".env"])
            print("  Created .env — edit it to add your API keys")
            print("  At minimum, you need ANTHROPIC_API_KEY for scoring")
            print("  See docs/FREE_API_SETUP.md for how to get free keys")
            print()
            return False
    return True


def check_deps():
    """Check if dependencies are installed."""
    try:
        import fastapi
        import anthropic
        import httpx
        return True
    except ImportError:
        return False


def install_deps():
    """Install required dependencies."""
    print("  Installing dependencies...")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"],
        check=True
    )
    print("  Done.")


def main():
    os.chdir(Path(__file__).parent)

    print("=" * 60)
    print("       LUMA DEALFLOW — Starting up...")
    print("=" * 60)
    print()

    # Check .env
    if not check_env():
        print("  Edit .env, then run: python start.py")
        print("=" * 60)
        sys.exit(0)

    # Check deps
    if not check_deps():
        install_deps()
    else:
        print("  Dependencies: OK")

    # Check Airtable config
    from app.core.config import get_settings
    settings = get_settings()
    print(f"  Airtable: {'OK' if settings.is_airtable_configured else 'NOT CONFIGURED (using fallback)'}")
    print(f"  Claude:   {'OK' if settings.is_claude_configured else 'NOT CONFIGURED (scoring disabled)'}")
    print(f"  Port:     {settings.port}")
    print()

    if not settings.is_claude_configured:
        print("  WARNING: Claude API key not set — scoring will be disabled")
        print("  Add ANTHROPIC_API_KEY to .env to enable AI scoring")
        print()

    print("  Starting server at http://localhost:8000")
    print("  Dashboard: http://localhost:8000")
    print("  API docs:  http://localhost:8000/docs")
    print("  Press Ctrl+C to stop")
    print("=" * 60)
    print()

    # Start uvicorn
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", settings.host,
        "--port", str(settings.port),
        "--reload"
    ])


if __name__ == "__main__":
    main()
