"""Loopback-only server shared by source and packaged launchers."""

import logging
import socket
import threading
import time
import webbrowser

import uvicorn

from rechorder.api.app import create_app


def run_server(*, port: int = 8000, open_browser: bool = False) -> None:
    # Keep ownership of the chosen port, including OS-assigned port 0. This avoids
    # probing and releasing a port that another process could claim before startup.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", port))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        app = create_app()
        server = uvicorn.Server(
            uvicorn.Config(app, loop="asyncio", http="h11", ws="none", lifespan="on")
        )
        stopped = threading.Event()

        def launch_browser() -> None:
            deadline = time.monotonic() + 30
            while not stopped.wait(0.1):
                if server.started:
                    try:
                        webbrowser.open(url)
                    except Exception:
                        logging.getLogger(__name__).exception("Could not open browser; use %s", url)
                    return
                if server.should_exit or time.monotonic() > deadline:
                    return

        print(f"ReChorder: {url}\nKeep this window open. Press Ctrl+C to stop.", flush=True)
        if open_browser:
            threading.Thread(target=launch_browser, daemon=True).start()
        try:
            server.run(sockets=[listener])
        finally:
            stopped.set()
            app.state.service.engine.dispose()
