"""Healthy Flet fixture with a declared asset directory."""

import flet as ft


def main(page: ft.Page) -> None:
    page.add(ft.Image(src="assets/logo.png"))


if __name__ == "__main__":
    ft.app(target=main, assets_dir="assets")
