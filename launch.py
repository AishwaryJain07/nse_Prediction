"""Launch a loopback-only Django development server on a free port."""
import webbrowser
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
from alphalens.wsgi import application

if __name__ == "__main__":
    with ThreadedWSGIServer(("127.0.0.1", 0), WSGIRequestHandler) as server:
        server.set_app(application)
        url = f"http://127.0.0.1:{server.server_port}/"
        print("AlphaLens", url, flush=True)
        webbrowser.open(url)
        server.serve_forever()
