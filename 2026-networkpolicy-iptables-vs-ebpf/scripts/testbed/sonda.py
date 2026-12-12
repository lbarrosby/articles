import time, urllib.request, sys
fim = time.time() + float(sys.argv[1])
while time.time() < fim:
    t = time.time()
    try:
        urllib.request.urlopen("http://srv:8080/echo", timeout=0.25).read(); ok = 1
    except Exception:
        ok = 0
    print(f"{t:.4f} {ok}", flush=True)
    time.sleep(max(0, 0.02 - (time.time() - t)))
