"""Broken Flet fixture: an extension and an undeclared asset."""

import flet as ft
import flet_audio


def main(page: ft.Page) -> None:
    page.add(ft.Image(src="assets/logo.png"))
    page.add(flet_audio.Audio(src="assets/logo.png"))


if __name__ == "__main__":
    ft.app(target=main)
