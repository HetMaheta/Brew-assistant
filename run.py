"""Start the app:  python run.py   then open http://127.0.0.1:8000"""
import uvicorn

if __name__ == "__main__":
    print("\n  Daily Brew Assistant -> http://127.0.0.1:8000\n")
    uvicorn.run("app.server:app", host="127.0.0.1", port=8000, log_level="warning")
