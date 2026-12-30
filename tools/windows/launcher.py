"""Desktop-only launcher. Never dispatch CLI actions from the executable."""
from pathlib import Path
import sys
import tkinter as tk

from jblibre.gui import App


if __name__ == "__main__":
    window = tk.Tk()
    window.iconbitmap(default=str(Path(__file__).with_name("JBLibre.ico")))
    # As in the Python GUI, this selects a port without opening it.
    port = sys.argv[2] if len(sys.argv) == 3 and sys.argv[1] == "--port" else None
    App(window, port=port)
    window.mainloop()
