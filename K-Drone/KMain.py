import sys

from App.KApp import KApp


if __name__ == "__main__":
    app = KApp()

    try:
        if not app.init():
            sys.exit(1)

        app.run()
    finally:
        app.deinit()
