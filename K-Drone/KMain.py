import sys

from App.KApp import KApp


if __name__ == "__main__":
    app = KApp()

    if not app.init():
        sys.exit(1)

    try:
        app.run()
    finally:
        app.deinit()
