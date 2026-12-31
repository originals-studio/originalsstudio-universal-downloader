"""Run the app against the local stand-in for YouTube:  python tests/dev_server.py 8777"""
import functools
import os
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tests")]
from test_engine import MEDIA, Ranged  # noqa: E402

s = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Ranged, directory=str(MEDIA)))
threading.Thread(target=s.serve_forever, daemon=True).start()
os.environ.update(FAKE_BASE=f"http://127.0.0.1:{s.server_port}", XDG_CONFIG_HOME=str(ROOT / "tests/cfg"), OL_HEADLESS="1", OL_PORT=sys.argv[1], no_proxy="127.0.0.1")
from loader.__main__ import main  # noqa: E402

main()
