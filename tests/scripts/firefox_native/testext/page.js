const out = document.getElementById("out");
(async () => {
  try {
    const ping = await browser.runtime.sendNativeMessage("net.local.lenslate", {id: 1, type: "ping"});
    out.textContent = "PING " + JSON.stringify(ping);
    const img = await (await fetch("sample.png")).blob();
    const bytes = new Uint8Array(await img.arrayBuffer());
    let s = ""; for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    const ans = await browser.runtime.sendNativeMessage("net.local.lenslate", {id: 2, type: "translate", image: btoa(s)});
    out.textContent += "\nTRANSLATE ok=" + ans.ok + " lines=" + ans.lines + " error=" + ans.error + " image=" + (ans.image || "").slice(0, 30) + " len=" + (ans.image || "").length;
  } catch (e) { out.textContent += "\nERROR " + e; }
  await fetch("http://127.0.0.1:" + location.hash.slice(1) + "/", {method: "POST", body: out.textContent});
})();
