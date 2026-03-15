#!/usr/bin/env python3
"""Google Photos Metadata Fixer — entry point."""

import tkinter as tk

from gui import MetadataFixerApp


def main() -> None:
    root = tk.Tk()
    MetadataFixerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
