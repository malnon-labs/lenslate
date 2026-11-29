# The browser extension's native-messaging path in a real Firefox

A real Firefox (headless, driven by Selenium) loads a tiny test extension that sends `ping` and `translate` to lenslate's
native host (`lenslate native-host`), the same host name, manifest type and messages as `browser-extension/`. The page
reports its result to a local HTTP server, because WebDriver cannot read a privileged extension page.

    python3 -m venv /tmp/ffvenv && /tmp/ffvenv/bin/pip install selenium       # Selenium finds geckodriver by itself
    mkdir -p WORK/ffhome/.mozilla/native-messaging-hosts                     # a scratch HOME for Firefox only
    # WORK/ffhome/launcher.sh:  #!/bin/sh  /  export HOME=<your real home>  /  exec env QT_QPA_PLATFORM=offscreen python3 <repo>/lenslate.py native-host
    # WORK/ffhome/.mozilla/native-messaging-hosts/net.local.lenslate.json: nativehost.manifest("firefox", launcher) as JSON
    cp -r testext ff_run.py WORK/ && cd WORK && /tmp/ffvenv/bin/python ff_run.py

Expected: `PING {"id":1,"ok":true,"version":...}` and `TRANSLATE ok=true lines=8 ... len=240238`. Verified 2026-11-29 with
Firefox 161. What it does NOT cover: the right-click menu itself (a native menu WebDriver cannot click) and Chromium
browsers (none installed here; their manifest needs `--chrome-id`). Firefox from Flatpak or Snap cannot start the host.
