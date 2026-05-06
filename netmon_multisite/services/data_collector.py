import pandas as pd
import requests
import time
from datetime import datetime
from config import PROMETHEUS_URL, DEVICES


def collect_metrics_history(hours=24):
    end   = time.time()
    start = end - hours * 3600
    records = []

    for device in DEVICES:
        job  = device["job"]
        name = device["name"]
        site = device["site"]

        if device["type"] in ["router", "switch"]:
            queries = {
                "traffic_in_bps":  f'irate(ifHCInOctets{{job="{job}"}}[5m])*8',
                "traffic_out_bps": f'irate(ifHCOutOctets{{job="{job}"}}[5m])*8',
                "in_errors":       f'ifInErrors{{job="{job}"}}',
                "out_errors":      f'ifOutErrors{{job="{job}"}}',
                "out_discards":    f'ifOutDiscards{{job="{job}"}}',
            }
            for label, metric in queries.items():
                results = _query_range(metric, start, end)
                for r in results:
                    iface = r["metric"].get("ifDescr", "unknown")
                    if iface in ["Null0", "NVI0"]:
                        continue
                    for ts, val in r["values"]:
                        records.append({
                            "timestamp": datetime.fromtimestamp(float(ts)),
                            "device":    name,
                            "site":      site,
                            "type":      device["type"],
                            "interface": iface,
                            "metric":    label,
                            "value":     float(val),
                        })

        elif device["type"] == "server":
            queries = {
                "cpu_percent":    f'100-(avg(irate(node_cpu_seconds_total{{job="{job}",mode="idle"}}[5m]))*100)',
                "mem_used_pct":   f'(1-node_memory_MemAvailable_bytes{{job="{job}"}}/node_memory_MemTotal_bytes{{job="{job}"}})*100',
                "disk_used_pct":  f'(1-node_filesystem_free_bytes{{job="{job}",mountpoint="/"}}/node_filesystem_size_bytes{{job="{job}",mountpoint="/"}})*100',
            }
            for label, metric in queries.items():
                results = _query_range(metric, start, end)
                for r in results:
                    for ts, val in r["values"]:
                        records.append({
                            "timestamp": datetime.fromtimestamp(float(ts)),
                            "device":    name,
                            "site":      site,
                            "type":      "server",
                            "interface": "system",
                            "metric":    label,
                            "value":     float(val),
                        })

    df = pd.DataFrame(records)
    if not df.empty:
        df.to_csv("data/metrics_history.csv", index=False)
        print(f" Đã thu thập {len(df)} records → data/metrics_history.csv")
    else:
        print(" Không có data nào, kiểm tra lại Prometheus")
    return df


def _query_range(promql, start, end, step="60"):
    try:
        r = requests.get(
            f"{PROMETHEUS_URL}/api/v1/query_range",
            params={"query": promql, "start": start, "end": end, "step": step},
            timeout=10,
        )
        data = r.json()
        if data["status"] == "success":
            return data["data"]["result"]
    except Exception as e:
        print(f"  [!] Lỗi query: {e}")
    return []


if __name__ == "__main__":
    print("=" * 50)
    print("  Thu thập metrics 24h từ Prometheus")
    print("=" * 50)
    df = collect_metrics_history(hours=24)

    if not df.empty:
        print(f"\n Thống kê data:")
        print(f"  Devices  : {list(df['device'].unique())}")
        print(f"  Sites    : {list(df['site'].unique())}")
        print(f"  Metrics  : {list(df['metric'].unique())}")
        print(f"  Từ       : {df['timestamp'].min()}")
        print(f"  Đến      : {df['timestamp'].max()}")
        print(f"\n{df.head(10)}")