"""The model downloader against a real local HTTP server: resume, damaged files, servers that ignore Range, 416."""
import hashlib
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import models

DATA = bytes(range(256)) * 4096          # 1 MiB of known bytes
SHA = hashlib.sha256(DATA).hexdigest()


class Server:
    """Serves DATA at /file. mode: "range" (honours Range), "norange" (always 200), "416" (Range past the end -> 416),
    "short" (cuts the body), "wrong" (other bytes)."""
    mode = "range"
    requests = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            data = DATA if Server.mode != "wrong" else bytes(len(DATA))
            rng = self.headers.get("Range")
            Server.requests.append(rng)
            start = 0
            if rng and Server.mode in ("range", "416", "short"):
                start = int(rng.split("=")[1].rstrip("-"))
                if start >= len(data):
                    self.send_response(416)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(206)
            else:
                self.send_response(200)
            body = data[start:]
            if Server.mode == "short" and not rng:
                body = body[:len(body) // 2]
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    @classmethod
    def start(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), cls.H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        return "http://127.0.0.1:%d/file" % cls.srv.server_port

    @classmethod
    def stop(cls):
        cls.srv.shutdown()
        cls.srv.server_close()


class DownloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.url = Server.start()

    @classmethod
    def tearDownClass(cls):
        Server.stop()

    def setUp(self):
        Server.mode, Server.requests = "range", []
        self.dir = tempfile.mkdtemp()
        self.dest = os.path.join(self.dir, "sub", "model.bin")
        self.progress = []

    def get(self, size=len(DATA), sha=SHA):
        return models._download(self.url, self.dest, lambda *a: self.progress.append(a), 0, size, size=size, sha=sha)

    def content(self):
        with open(self.dest, "rb") as f:
            return f.read()

    def test_a_plain_download_is_checked_and_moved_into_place(self):
        self.assertEqual(self.get(), len(DATA))
        self.assertEqual(self.content(), DATA)
        self.assertFalse(os.path.exists(self.dest + ".part") or os.path.exists(self.dest + ".lock"))
        self.assertTrue(any("checking" in p[2] for p in self.progress))

    def test_an_interrupted_download_resumes_from_where_it_stopped(self):
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA[:300000])
        self.get()
        self.assertEqual(self.content(), DATA)
        self.assertEqual(Server.requests, ["bytes=300000-"])

    def test_a_server_that_ignores_range_starts_over_instead_of_corrupting_the_file(self):
        Server.mode = "norange"
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA[:1000])
        self.get()
        self.assertEqual(self.content(), DATA)

    def test_a_part_that_is_already_whole_is_only_checked_not_asked_for_again(self):
        """Was a permanent failure: the whole file as .part (the run stopped before the check) made the next try ask for
        'bytes=<size>-', the server said 416 and every later try failed the same way."""
        Server.mode = "416"
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA)
        self.get()
        self.assertEqual(self.content(), DATA)
        self.assertEqual(Server.requests, [], "no request at all")

    def test_a_part_that_is_bigger_than_the_file_is_thrown_away(self):
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA + b"extra")
        self.get()
        self.assertEqual(self.content(), DATA)

    def test_a_416_for_an_unknown_size_asks_for_the_whole_file_once(self):
        Server.mode = "416"
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA + b"x" * 10)           # larger than the file; its true size is not known to the caller
        models._download(self.url, self.dest, lambda *a: None, 0, 0, size=0, sha=None)
        self.assertEqual(self.content(), DATA)
        self.assertEqual(Server.requests[1:], [None])

    def test_a_damaged_file_is_not_kept(self):
        Server.mode = "wrong"
        with self.assertRaises(RuntimeError) as cm:
            self.get()
        self.assertIn("damaged", str(cm.exception))
        self.assertFalse(os.path.exists(self.dest))
        self.assertFalse(os.path.exists(self.dest + ".part"), "a bad part must not be resumed")

    def test_a_short_download_keeps_the_part_to_resume(self):
        Server.mode = "short"
        with self.assertRaises(RuntimeError) as cm:
            self.get()
        self.assertIn("incomplete", str(cm.exception))
        self.assertTrue(os.path.exists(self.dest + ".part"))
        self.assertFalse(os.path.exists(self.dest))
        self.get()                                  # try again: resumes, completes
        self.assertEqual(self.content(), DATA)

    def test_two_downloads_of_one_file_cannot_run_at_once(self):
        import fcntl
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaises(RuntimeError) as cm:
                self.get()
        self.assertIn("already being downloaded", str(cm.exception))

    def test_no_size_and_no_checksum_still_downloads(self):
        self.assertEqual(models._download(self.url, self.dest, lambda *a: None, 0, 0), len(DATA))


if __name__ == "__main__":
    unittest.main()
