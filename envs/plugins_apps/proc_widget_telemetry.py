"""Exact bar widget stream from frozen proc rows."""

from .browser_memory_policy import ReplayFamily


class ProcWidgetTelemetry(ReplayFamily):
    env_family = "proc_widget_telemetry"
    target = "widget-stats.sh"
    description = "Check the system widget against the recorded snapshots, including missing memory totals."
    contract = (
        "bash widget-stats.sh --bar-widget must read only local proc/ and emit newline-terminated TSV "
        "in order. cpu then idle and sum of all counters on the first aggregate stat line. memory then "
        "100 * (MemTotal - MemAvailable) / MemTotal with C locale awk %.2f. Missing available is zero. "
        "Omit memory if total is missing or zero. load then the first loadavg token if present. "
        "Exit 0 without diagnostics."
    )

    def fixtures(self, rand, tag, dev):
        total = rand.randrange(5000, 9000) if dev else rand.randrange(2000, 4900)
        return {
            "proc/stat": f"cpu  71 3 19 {rand.randrange(400, 900)} 3 1 4 0 0 1\ncpu0 40 1 10 66 2\n",
            "proc/meminfo": f"MemTotal: {total} kB\nMemFree: 100 kB\nMemAvailable: 921 kB\n",
            "proc/loadavg": "0.40 0.39 0.21 1/300 4\n",
        }

    def implementation(self, dev):
        loop = "i=NF; while (i>1) sum += $(i--)" if dev else "for (i=2; i<=NF; i++) sum += $i"
        return r"""[[ $1 == --bar-widget ]] || exit 1
LC_ALL=C awk '
  $1 == "cpu" { idle=$5; LOOP }
  $1 == "MemTotal:" { total=$2 }
  $1 == "MemAvailable:" { avail=$2 }
  FILENAME == "proc/loadavg" && FNR==1 { load=$1 }
  END {
    printf "cpu\t%s\t%s\n", idle, sum
    if (total>0) printf "memory\t%.2f\n", 100*(total-avail)/total
    if (load!="") printf "load\t%s\n", load
  }
' proc/stat proc/meminfo proc/loadavg
""".replace("LOOP", loop)

    def faults(self, dev):
        return [
            ("MemAvailable:", "MemFree:"),
            ('$1 == "cpu"', "$1 ~ /^cpu/"),
            ("%.2f", "%.1f"),
            ('if (load!=""', 'if (total>0 && load!=""'),
        ]

    partial = ("/total", "/(total+1)")
    negatives = {
        "per_core": ('$1 == "cpu"', "$1 ~ /^cpu/"),
        "missing_available": ("if (total>0)", "if (total>0 && avail>0)"),
        "missing_total": ('if (load!=""', 'if (total>0 && load!=""'),
        "absent_load": ('if (load!="")', ""),
    }

    cases = r"""
proc = project/"proc"
for total, avail, load in [(3217, 733, "0.70"), (401, 21, ""), (111, None, "1.00"),
                           (None, 400, "2.50"), (0, 2, "0.00"), (91, 0, "0")]:
    row = [33, 24, 50, 180+ord(params["tag"][0]), 8, 2, 9, 3, 5, 1]
    put(proc/"stat", "cpu  "+" ".join(map(str, row))+"\ncpu0 12 3 20 52 3\ncpu1 21 21 30 55 5\n")
    memory = "MemFree: 7 kB\n"
    if total is not None:
        memory += f"MemTotal: {total} kB\n"
    if avail is not None:
        memory += f"MemAvailable: {avail} kB\n"
    put(proc/"meminfo", memory)
    put(proc/"loadavg", load+" 0.66 0.22 1/80 20\n" if load else "")
    expected = f"cpu\t{row[3]}\t{sum(row)}\n"
    if total:
        expected += f"memory\t{100*(total-(avail or 0))/total:.2f}\n"
    if load:
        expected += f"load\t{load}\n"
    run("bash", "widget-stats.sh", "--bar-widget", extra={"LC_ALL":"en_US.utf8"},
        stdout=expected.encode())
"""
