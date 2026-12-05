"""Broken Tkinter fixture: Tcl/Tk data and the icon are missing."""

import tkinter as tk


def main() -> None:
    """Start the fixture application."""
    root = tk.Tk()
    root.title("TkBroken")
    root.iconbitmap("assets/missing.ico")
    root.mainloop()


if __name__ == "__main__":
    main()
