"""Fixture that references a resource that does not exist."""

from __future__ import annotations


def load_logo() -> bytes:
    """Read a missing literal resource."""
    with open("assets/logo.png", "rb") as handle:
        return handle.read(16)


def main() -> None:
    """Start the fixture application."""
    _ = load_logo()


if __name__ == "__main__":
    main()
