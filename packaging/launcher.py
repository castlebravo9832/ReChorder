"""Double-click starts the local UI; arguments retain the regular CLI."""

import multiprocessing
import sys

from rechorder.cli import app

if __name__ == "__main__":
    multiprocessing.freeze_support()
    if len(sys.argv) == 1:
        sys.argv.extend(["serve", "--port", "0", "--open-browser"])
    app()
