from companion import ensure_token  # noqa: F401
import server

if __name__ == "__main__":
    print("starting companion bridge 8766")
    server.app.run(host="127.0.0.1", port=8766, debug=False, use_reloader=False)
