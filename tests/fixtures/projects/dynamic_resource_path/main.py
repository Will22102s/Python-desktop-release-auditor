"""Fixture with computed resource paths."""

from __future__ import annotations


def load_named(name: str) -> bytes:
    """Read a resource whose name is computed."""
    with open(f"assets/{name}.png", "rb") as handle:
        return handle.read(16)


def load_from(path: str) -> bytes:
    """Read a resource whose full path is supplied."""
    with open(path, "rb") as handle:
        return handle.read(16)


def main() -> None:
    """Start the fixture application."""
    _ = load_named("logo")
    _ = load_from("assets/logo.png")


if __name__ == "__main__":
    main()
