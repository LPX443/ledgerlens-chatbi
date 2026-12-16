import argparse
import threading
import time
import webbrowser
from contextlib import nullcontext

import uvicorn

from .api import create_app
from .runtime import serve_model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8720)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--docker", action="store_true")
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--model-port", type=int, default=18834)
    parser.add_argument("--idle-minutes", type=int, default=0)
    args = parser.parse_args()
    with serve_model(args.model_port, args.cpu) if args.local else nullcontext():
        app = create_app()
        config = uvicorn.Config(
            app,
            host="0.0.0.0" if args.docker else "127.0.0.1",
            port=args.port,
            access_log=False,
        )
        server = uvicorn.Server(config)
        if args.idle_minutes > 0:
            last_request = time.monotonic()

            @app.middleware("http")
            async def touch(request, call_next):
                nonlocal last_request
                last_request = time.monotonic()
                return await call_next(request)

            def idle_guard():
                while not server.should_exit:
                    time.sleep(10)
                    if time.monotonic() - last_request >= args.idle_minutes * 60:
                        server.should_exit = True

            threading.Thread(target=idle_guard, daemon=True).start()
        if args.open:
            threading.Timer(
                1.6, webbrowser.open, args=(f"http://127.0.0.1:{args.port}/",)
            ).start()
        server.run()


if __name__ == "__main__":
    main()
