"""Report attempts by Python to reach the network in the test process."""
from pathlib import Path
import sys
import unittest

attempts = []


def deny_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto", "urllib.Request"}:
        attempts.append(event)
        raise AssertionError(event)


if __name__ == "__main__":
    sys.addaudithook(deny_network)
    root = Path(__file__).resolve().parents[1]
    suite = unittest.defaultTestLoader.discover(str(root/"tests"), top_level_dir=str(root))
    run = unittest.TextTestRunner(verbosity=2).run(suite)
    print("Blocked network events:", attempts)
    sys.exit(int(bool(attempts) or not run.wasSuccessful() or not run.testsRun))
