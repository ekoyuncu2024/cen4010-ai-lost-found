import os, subprocess, sys
os.environ.setdefault("LOSTFOUND_DB","data/lostfound.db")
subprocess.run([sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000"],check=False)
