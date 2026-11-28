"""
Start the whole Code Breakers Online Banking system with one command:

    python3 run_all.py

It asks for the MySQL password once, then starts three programs that all use the
same online_banking database:

    Customer & staff website   http://127.0.0.1:5050        (app.py, Labs 3-4, final project)
    Banking web service (API)  http://127.0.0.1:5001/api    (web_service/service.py, Lab 5)
    Web service test page      http://127.0.0.1:5002        (api_tester/tester.py, Lab 5)

Press Ctrl+C to stop all three.
"""
import getpass
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

PROGRAMS = [
    ("Customer & staff website ", "http://127.0.0.1:5050", HERE, "app.py"),
    ("Banking web service (API)", "http://127.0.0.1:5001/api", os.path.join(HERE, "web_service"), "service.py"),
    ("Web service test page    ", "http://127.0.0.1:5002", os.path.join(HERE, "api_tester"), "tester.py"),
]


def main():
    env = dict(os.environ)
    if not env.get("DB_PASSWORD"):
        env["DB_PASSWORD"] = getpass.getpass("MySQL password for user '%s': " % env.get("DB_USER", "root"))

    procs = []
    try:
        for name, url, folder, script in PROGRAMS:
            procs.append(subprocess.Popen([sys.executable, script], cwd=folder, env=env))
        time.sleep(2)
        print("\nCode Breakers Online Banking is running:")
        for name, url, _, _ in PROGRAMS:
            print(f"  {name}  {url}")
        print("\nPress Ctrl+C to stop everything.\n")
        while all(p.poll() is None for p in procs):
            time.sleep(1)
        print("One of the programs stopped (see the messages above). Stopping the others.")
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    main()
