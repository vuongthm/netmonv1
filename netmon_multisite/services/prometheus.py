# ============================================================
# services/prometheus.py
# ============================================================

import subprocess, threading, time, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import PROMETHEUS_URL, DEVICES

_ping_cache = {}
_ping_lock  = threading.Lock()
_PING_TTL   = 10


def ping_check(ip: str, timeout: int = 2) -> bool:
    now = time.time()
    with _ping_lock:
        c = _ping_cache.get(ip)
        if c and (now - c[1]) < _PING_TTL:
            return c[0]
    try:
        r = subprocess.run(["ping","-c","1","-W",str(timeout),ip],
                           capture_output=True, timeout=timeout+1)
        alive = r.returncode == 0
    except Exception:
        alive = False
    with _ping_lock:
        _ping_cache[ip] = (alive, time.time())
    return alive


def ping_all(devices):
    results = {}
    with ThreadPoolExecutor(max_workers=20) as ex:
        futs = {ex.submit(ping_check, d["ip"]): d["ip"] for d in devices}
        for f in as_completed(futs):
            results[futs[f]] = f.result() if not f.exception() else False
    return results


def query(promql):
    try:
        r = requests.get(f"{PROMETHEUS_URL}/api/v1/query",
                         params={"query": promql}, timeout=5)
        d = r.json()
        return d["data"]["result"] if d["status"] == "success" else []
    except Exception:
        return []


def query_val(promql):
    """Trả về float hoặc None nếu không có data."""
    r = query(promql)
    if r:
        try:
            return float(r[0]["value"][1])
        except Exception:
            pass
    return None


def query_range(promql, minutes=60, step="1m"):
    try:
        end = time.time(); start = end - minutes*60
        r = requests.get(f"{PROMETHEUS_URL}/api/v1/query_range",
                         params={"query":promql,"start":start,"end":end,"step":step},
                         timeout=8)
        d = r.json()
        return d["data"]["result"] if d["status"] == "success" else []
    except Exception:
        return []


SKIP = {"Null0","NVI0","lo0","lo","Nu0"}


def get_interfaces_with_admin(job):
    oper  = query(f'ifOperStatus{{job="{job}"}}')
    admin = query(f'ifAdminStatus{{job="{job}"}}')
    spd   = query(f'ifHighSpeed{{job="{job}"}}')
    am    = {r["metric"].get("ifIndex",""): int(float(r["value"][1])) for r in admin}
    sm    = {r["metric"].get("ifIndex",""): int(float(r["value"][1])) for r in spd}
    ifaces = []
    for r in oper:
        m = r["metric"]
        n = m.get("ifDescr", m.get("ifName","unknown"))
        if n in SKIP: continue
        idx = m.get("ifIndex","")
        ifaces.append({
            "name":         n,
            "alias":        m.get("ifAlias",""),
            "index":        idx,
            "status":       int(float(r["value"][1])),
            "admin_status": am.get(idx, 1),
            "speed_mbps":   sm.get(idx, 0),
        })
    return sorted(ifaces, key=lambda x: x["name"]), am


def get_device_uptime(job):
    r = query(f'sysUpTime{{job="{job}"}}')
    return float(r[0]["value"][1])/100 if r else None


def get_traffic(job):
    in_r  = query(f'irate(ifHCInOctets{{job="{job}"}}[5m])*8')
    out_r = query(f'irate(ifHCOutOctets{{job="{job}"}}[5m])*8')
    t = {}
    for r in in_r:
        m=r["metric"]; n=m.get("ifDescr",m.get("ifName",""))
        if n in SKIP: continue
        idx=m.get("ifIndex","")
        t.setdefault(idx,{"name":n,"alias":m.get("ifAlias",""),"in_bps":0,"out_bps":0})
        t[idx]["in_bps"]=float(r["value"][1])
    for r in out_r:
        m=r["metric"]; n=m.get("ifDescr",m.get("ifName",""))
        if n in SKIP: continue
        idx=m.get("ifIndex","")
        t.setdefault(idx,{"name":n,"alias":m.get("ifAlias",""),"in_bps":0,"out_bps":0})
        t[idx]["out_bps"]=float(r["value"][1])
    return list(t.values())


def get_errors(job):
    """irate → errors/giây, không phải tổng tích lũy."""
    e = {}
    def add(results, key):
        for r in results:
            m=r["metric"]; n=m.get("ifDescr",m.get("ifName",""))
            if n in SKIP: continue
            idx=m.get("ifIndex","")
            e.setdefault(idx,{"name":n,"in_errors":0.0,"out_errors":0.0,
                               "in_discards":0.0,"out_discards":0.0})
            e[idx][key]=float(r["value"][1])
    add(query(f'irate(ifInErrors{{job="{job}"}}[5m])'),    "in_errors")
    add(query(f'irate(ifOutErrors{{job="{job}"}}[5m])'),   "out_errors")
    add(query(f'irate(ifInDiscards{{job="{job}"}}[5m])'),  "in_discards")
    add(query(f'irate(ifOutDiscards{{job="{job}"}}[5m])'), "out_discards")
    return list(e.values())


def get_server_metrics(job, role=""):
    """
    Lấy đầy đủ metrics server bao gồm:
    - Tài nguyên: CPU, RAM, Disk, Load, Uptime
    - Kết nối: TCP connections, net traffic
    - Visitors: HTTP requests/s, DNS queries/s, FTP sessions
                từ mtail và textfile collector
    """
    # ── Tài nguyên cơ bản ─────────────────────────────────
    cpu      = query_val(f'100-(avg by(instance)(irate(node_cpu_seconds_total{{job="{job}",mode="idle"}}[5m]))*100)')
    mt       = query_val(f'node_memory_MemTotal_bytes{{job="{job}"}}')
    mf       = query_val(f'node_memory_MemAvailable_bytes{{job="{job}"}}')
    dt       = query_val(f'node_filesystem_size_bytes{{job="{job}",mountpoint="/"}}')
    df       = query_val(f'node_filesystem_free_bytes{{job="{job}",mountpoint="/"}}')
    uptime   = query_val(f'node_time_seconds{{job="{job}"}}-node_boot_time_seconds{{job="{job}"}}')
    tcp_conn = query_val(f'node_netstat_Tcp_CurrEstab{{job="{job}"}}')
    net_in   = query_val(f'sum(irate(node_network_receive_bytes_total{{job="{job}",device!="lo"}}[5m]))*8')
    net_out  = query_val(f'sum(irate(node_network_transmit_bytes_total{{job="{job}",device!="lo"}}[5m]))*8')
    load1    = query_val(f'node_load1{{job="{job}"}}')
    load5    = query_val(f'node_load5{{job="{job}"}}')

    # ── Active connections từ textfile collector ───────────
    # (script collect-connections.sh chạy mỗi phút)
    http_conn  = query_val(f'active_connections{{job="{job}",service="http"}}')
    ftp_conn   = query_val(f'active_connections{{job="{job}",service="ftp"}}')
    total_conn = query_val(f'active_connections{{job="{job}",service="total"}}')

    # ── Unique visitors từ textfile collector ──────────────
    nginx_visitors = query_val(f'unique_visitors{{job="{job}",service="nginx"}}')
    ftp_visitors   = query_val(f'unique_visitors{{job="{job}",service="ftp"}}')
    dns_visitors   = query_val(f'unique_visitors{{job="{job}",service="dns"}}')

    # ── HTTP requests/s từ mtail (Server02) ───────────────
    # mtail-nginx job name pattern: mtail-nginx-{site}
    # Lấy theo instance IP để khớp đúng server
    http_rps_200 = query_val(f'sum(rate(http_requests_total{{job=~"mtail-nginx.*"}}[5m]))')
    http_rps_all = query_val(f'sum(rate(http_requests_total{{job=~"mtail-nginx.*"}}[1m]))')

    # ── DNS queries/s từ mtail (Server01) ─────────────────
    dns_qps = query_val(f'sum(rate(dns_queries_total{{job=~"mtail-dns.*"}}[5m]))')

    # ── FTP sessions từ mtail (Server01) ──────────────────
    ftp_sessions = query_val(f'sum(ftp_sessions_total{{job=~"mtail-ftp.*"}})')
    ftp_logins   = query_val(f'sum(ftp_logins_total{{job=~"mtail-ftp.*",result="success"}})')

    # ── Nginx connections từ nginx_exporter (Server02) ────
    nginx_active  = query_val(f'nginx_connections_active{{job=~"nginx-.*"}}')
    nginx_waiting = query_val(f'nginx_connections_waiting{{job=~"nginx-.*"}}')
    nginx_handled = query_val(f'rate(nginx_connections_accepted_total{{job=~"nginx-.*"}}[5m])')

    mp = (1-mf/mt)*100  if mt and mf  else None
    dp = (1-df/dt)*100  if dt and df  else None

    return {
        # Tài nguyên
        "cpu_percent":        round(cpu,2)     if cpu      is not None else None,
        "mem_total_gb":       round(mt/1e9,2)  if mt                   else None,
        "mem_used_percent":   round(mp,2)      if mp       is not None else None,
        "disk_total_gb":      round(dt/1e9,2)  if dt                   else None,
        "disk_used_percent":  round(dp,2)      if dp       is not None else None,
        "uptime_seconds":     uptime,
        "load1":              round(load1,2)   if load1    is not None else None,
        "load5":              round(load5,2)   if load5    is not None else None,

        # Mạng
        "tcp_connections":    int(tcp_conn)    if tcp_conn is not None else None,
        "net_in_bps":         round(net_in,0)  if net_in   is not None else None,
        "net_out_bps":        round(net_out,0) if net_out  is not None else None,

        # Active connections (textfile)
        "http_active_conn":   int(http_conn)   if http_conn  is not None else None,
        "ftp_active_conn":    int(ftp_conn)    if ftp_conn   is not None else None,
        "total_active_conn":  int(total_conn)  if total_conn is not None else None,

        # Visitors (textfile - tổng từ log)
        "nginx_unique_visitors": int(nginx_visitors) if nginx_visitors is not None else None,
        "ftp_unique_visitors":   int(ftp_visitors)   if ftp_visitors   is not None else None,
        "dns_unique_visitors":   int(dns_visitors)   if dns_visitors   is not None else None,

        # Realtime metrics (mtail)
        "http_rps":           round(http_rps_200,2)  if http_rps_200  is not None else None,
        "dns_qps":            round(dns_qps,2)        if dns_qps       is not None else None,
        "ftp_sessions":       int(ftp_sessions)       if ftp_sessions  is not None else None,
        "ftp_login_success":  int(ftp_logins)         if ftp_logins    is not None else None,

        # Nginx exporter
        "nginx_active_conn":  int(nginx_active)   if nginx_active  is not None else None,
        "nginx_waiting_conn": int(nginx_waiting)  if nginx_waiting is not None else None,
        "nginx_handled_rps":  round(nginx_handled,2) if nginx_handled is not None else None,
    }


def get_chart_data(job, device_type, minutes=60):
    step = "1m" if minutes<=60 else "5m" if minutes<=360 else "15m"
    def pts(r): return [[float(v[0])*1000,float(v[1])] for v in r[0].get("values",[])] if r else []
    charts = {}
    if device_type in ("router","switch","firewall"):
        charts["traffic_in"]  = pts(query_range(f'sum(irate(ifHCInOctets{{job="{job}"}}[5m]))*8', minutes, step))
        charts["traffic_out"] = pts(query_range(f'sum(irate(ifHCOutOctets{{job="{job}"}}[5m]))*8', minutes, step))
        charts["errors"]      = pts(query_range(f'sum(irate(ifInErrors{{job="{job}"}}[5m]))', minutes, step))
        charts["discards"]    = pts(query_range(f'sum(irate(ifInDiscards{{job="{job}"}}[5m]))', minutes, step))
    elif device_type == "server":
        charts["cpu"]     = pts(query_range(f'100-(avg by(instance)(irate(node_cpu_seconds_total{{job="{job}",mode="idle"}}[5m]))*100)', minutes, step))
        charts["mem"]     = pts(query_range(f'(1-node_memory_MemAvailable_bytes{{job="{job}"}}/node_memory_MemTotal_bytes{{job="{job}"}})*100', minutes, step))
        charts["disk"]    = pts(query_range(f'(1-node_filesystem_free_bytes{{job="{job}",mountpoint="/"}}/node_filesystem_size_bytes{{job="{job}",mountpoint="/"}})*100', minutes, step))
        charts["net_in"]  = pts(query_range(f'sum(irate(node_network_receive_bytes_total{{job="{job}",device!="lo"}}[5m]))*8', minutes, step))
        charts["net_out"] = pts(query_range(f'sum(irate(node_network_transmit_bytes_total{{job="{job}",device!="lo"}}[5m]))*8', minutes, step))
        charts["load"]    = pts(query_range(f'node_load1{{job="{job}"}}', minutes, step))
        # HTTP requests chart (nếu có mtail)
        http_chart = query_range(f'sum(rate(http_requests_total{{job=~"mtail-nginx.*"}}[1m]))', minutes, step)
        if http_chart:
            charts["http_rps"] = pts(http_chart)
        dns_chart = query_range(f'sum(rate(dns_queries_total{{job=~"mtail-dns.*"}}[1m]))', minutes, step)
        if dns_chart:
            charts["dns_qps"] = pts(dns_chart)
    return charts


def _build_device(device, is_alive):
    d = dict(device)
    if not is_alive:
        d.update({"status":"offline","uptime":None,"interfaces":[],
                  "traffic":[],"errors":[],"server_metrics":None,"admin_status_map":{}})
        return d
    dtype = device["type"]
    if dtype in ("router","switch","firewall"):
        ifaces, am = get_interfaces_with_admin(device["job"])
        d.update({
            "uptime":           get_device_uptime(device["job"]),
            "interfaces":       ifaces,
            "admin_status_map": am,
            "traffic":          get_traffic(device["job"]),
            "errors":           get_errors(device["job"]),
            "server_metrics":   None,
        })
        mdown = [i for i in ifaces
                 if i["status"]==2 and i.get("alias","").strip()
                 and i.get("admin_status",1)==1]
        d["status"] = "warning" if mdown else ("warning" if not ifaces else "up")
    elif dtype == "server":
        sm = get_server_metrics(device["job"], device.get("role",""))
        d.update({
            "server_metrics":   sm,
            "interfaces":       [],
            "admin_status_map": {},
            "traffic":          [],
            "errors":           [],
            "uptime":           sm.get("uptime_seconds") if sm else None,
        })
        if sm and sm.get("cpu_percent") is not None:
            c = sm.get("cpu_percent",0)
            m = sm.get("mem_used_percent",0)
            dk = sm.get("disk_used_percent",0)
            d["status"] = "critical" if(c>90 or m>90 or dk>90) else \
                          "warning"  if(c>75 or m>80 or dk>80) else "up"
        else:
            d["status"] = "warning"
    return d


def get_all_device_data():
    ping_results = ping_all(DEVICES)
    all_data = [None]*len(DEVICES)
    def fetch(idx, device):
        return idx, _build_device(device, ping_results.get(device["ip"],False))
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fetch,i,d): i for i,d in enumerate(DEVICES)}
        for f in as_completed(futs):
            try:
                idx, res = f.result()
                all_data[idx] = res
            except Exception as e:
                print(f"[Prometheus] fetch error: {e}")
    return [d for d in all_data if d]


def format_uptime(s):
    if s is None: return "N/A"
    s=int(s); d,h,m=s//86400,(s%86400)//3600,(s%3600)//60
    if d>0: return f"{d}d {h}h {m}m"
    elif h>0: return f"{h}h {m}m"
    return f"{m}m"


def format_bps(bps):
    if bps is None: return "N/A"
    if bps>=1e9:   return f"{bps/1e9:.2f} Gbps"
    elif bps>=1e6: return f"{bps/1e6:.2f} Mbps"
    elif bps>=1e3: return f"{bps/1e3:.2f} Kbps"
    return f"{bps:.0f} bps"

# ---------------------------------------------------------------------------
# build_prometheus_context — dùng cho AI chatbot
# ---------------------------------------------------------------------------

def prometheus_alive() -> bool:
    try:
        import requests as _req
        return _req.get(f"{PROMETHEUS_URL}/-/healthy", timeout=3).status_code == 200
    except Exception:
        return False


def build_prometheus_context() -> tuple[str, bool, bool]:
    """
    Build context string từ Prometheus data cho AI chatbot (multisite).
    Trả về (context_text, prometheus_alive, has_data).
    """
    if not prometheus_alive():
        return "ERROR: Prometheus is not responding.", False, False

    import datetime as _dt
    lines    = [f"LIVE SYSTEM DATA — MULTISITE ({_dt.datetime.now():%Y-%m-%d %H:%M:%S})\n"]
    has_data = False

    # Nhóm thiết bị theo site
    sites: dict = {}
    for device in DEVICES:
        sites.setdefault(device.get("site", "—"), []).append(device)

    for site_name, devices in sorted(sites.items()):
        lines.append(f"\n=== SITE {site_name.upper()} ===")

        for device in devices:
            name, job, dtype = device["name"], device["job"], device["type"]
            lines.append(f"\n[{name}] type={dtype} ip={device['ip']}")

            if dtype in ("firewall", "router", "switch"):
                uptime = query_val(f'sysUpTime{{job="{job}"}}')
                if uptime:
                    s = int(uptime / 100)
                    lines.append(f"  uptime: {s // 86400}d {(s % 86400) // 3600}h")
                    has_data = True

                iup   = query(f'ifOperStatus{{job="{job}"}} == 1')
                idown = query(f'ifOperStatus{{job="{job}"}} == 2')

                if iup or idown:
                    has_data = True
                    up_names   = [r["metric"].get("ifDescr", "?") for r in iup   if r["metric"].get("ifDescr") not in SKIP]
                    down_names = [r["metric"].get("ifDescr", "?") for r in idown if r["metric"].get("ifDescr") not in SKIP]
                    if up_names:   lines.append(f"  interfaces UP: {', '.join(up_names)}")
                    if down_names: lines.append(f"  interfaces DOWN: {', '.join(down_names)} <ALERT>")

                tin  = query_val(f'sum(irate(ifHCInOctets{{job="{job}"}}[5m]))*8')
                tout = query_val(f'sum(irate(ifHCOutOctets{{job="{job}"}}[5m]))*8')
                if tin is not None:
                    lines.append(f"  traffic: in={format_bps(tin)} out={format_bps(tout or 0)}")

            elif dtype == "server":
                sm = get_server_metrics(job, device.get("role", ""))
                if sm.get("cpu_percent") is not None:
                    has_data = True
                    lines.append(f"  cpu={sm['cpu_percent']:.1f}%{' <HIGH>' if sm['cpu_percent'] > 80 else ''}")
                    if sm.get("mem_used_percent"):
                        lines.append(f"  ram={sm['mem_used_percent']:.1f}%{' <HIGH>' if sm['mem_used_percent'] > 85 else ''}")
                    if sm.get("disk_used_percent"):
                        lines.append(f"  disk={sm['disk_used_percent']:.1f}%{' <HIGH>' if sm['disk_used_percent'] > 85 else ''}")
                else:
                    lines.append("  NO DATA — Node Exporter may not be running")

    return "\n".join(lines), True, has_data
