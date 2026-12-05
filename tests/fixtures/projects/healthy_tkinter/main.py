"""Healthy Tkinter fixture with an icon reference."""

import tkinter as tk


def main() -> None:
    """Start the fixture application."""
    root = tk.Tk()
    root.title("TkNotes")
    root.iconbitmap("assets/app.ico")
    root.mainloop()


if __name__ == "__main__":
    main()
