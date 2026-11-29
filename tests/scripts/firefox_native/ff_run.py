import os, sys, time, uuid, threading, http.server, re, shutil
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
S = os.getcwd()
got = []
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        got.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
        self.send_response(200); self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers()
    def do_OPTIONS(self):
        self.send_response(200); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Headers", "*"); self.end_headers()
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H); port = srv.server_port
threading.Thread(target=srv.serve_forever, daemon=True).start()
shutil.rmtree(S + "/testext_run", ignore_errors=True); shutil.copytree(S + "/testext", S + "/testext_run")
open(S + "/testext_run/bg.js", "w").write(open(S + "/testext/bg.js").read().replace("PORT", "'%d'" % port))
os.environ["HOME"] = S + "/ffhome"
opts = Options(); opts.add_argument("-headless")
d = webdriver.Firefox(options=opts)
try:
    d.install_addon(S + "/testext_run", temporary=True)
    for _ in range(150):
        if got: break
        time.sleep(1)
    print(got[0] if got else "NO RESULT")
finally:
    d.quit()
