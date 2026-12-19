"""Start the Smart Lost and Found System website: python run_web.py"""

import threading
import webbrowser

from web.app import create_app

HOST, PORT = "127.0.0.1", 5000
URL = f"http://{HOST}:{PORT}"

if __name__ == "__main__":
    print(f"\nSmart Lost and Found System is starting.\nOpen {URL} in your browser.")
    print("Press Ctrl+C to stop.\n")
    # Open the browser a moment after the server is listening.
    threading.Timer(1.5, lambda: webbrowser.open(URL)).start()
    try:
        create_app().run(host=HOST, port=PORT, debug=False)
    except OSError as error:
        print(f"Could not start on port {PORT}: {error}")
        print("Another program may be using this port. Close it and try again.")
        raise SystemExit(1)
