import json, socket, subprocess, sys, time

TARGETS = [("169.50.226.146", 5985), ("169.50.226.145", 5985), ("169.50.226.146", 443),
           ("169.50.226.145", 443), ("169.50.226.137", 5985), ("149.7.32.52", 443),
           ("149.7.32.52", 5985), ("169.50.226.139", 443), ("169.50.226.139", 22)]

def tcp(h, p, ms=4000):
    t0 = time.time()
    s = socket.socket()
    s.settimeout(ms / 1000.0)
    try:
        s.connect((h, p))
        return "OPEN %.0fms" % ((time.time() - t0) * 1000)
    except socket.timeout:
        return "TIMEOUT"
    except Exception as e:
        return "ERR %s" % type(e).__name__
    finally:
        s.close()

def sh(cmd, t=25):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
        return (r.stdout + r.stderr).strip()
    except Exception as e:
        return "EXC %s" % e

out = []
out.append("EGRESS=%s" % sh("curl -s -m 10 https://api.ipify.org"))
out.append("ORG=%s" % sh("curl -s -m 10 https://ipinfo.io/org"))
out.append("HOST=%s %s" % (socket.gethostname(), time.strftime("%FT%TZ", time.gmtime())))
for h, p in TARGETS:
    out.append("TCP %s:%s = %s" % (h, p, tcp(h, p)))

UA = "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
for url in ["https://169.50.226.139/"]:
    out.append("GET %s -> %s" % (url, sh("curl -sk -m 15 -A '%s' -o /dev/null -w '%%{http_code} %%{size_download}' %s" % (UA, url))))

for host, port in [("169.50.226.146", 5985), ("169.50.226.145", 5985)]:
    for scheme in ["http", "https"]:
        u = "%s://%s:%d/wsman" % (scheme, host, port)
        r = sh("curl -sk -m 12 -A '%s' --http1.1 -o /tmp/b -D /tmp/h -w 'st=%%{http_code} sz=%%{size_download} err=%%{errormsg}' -X POST -H 'Content-Type: application/soap+xml;charset=UTF-8' --data '' '%s'" % (UA, u), 30)
        hdr = sh("grep -i -E '^(server|www-authenticate|allow|content-length):' /tmp/h | tr -d '\\r' | tr '\\n' ' '")
        body = sh("head -c 160 /tmp/b")
        out.append("POST %s -> %s | %s | body=%s" % (u, r, hdr, body))
        time.sleep(1)

open("out_net.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
