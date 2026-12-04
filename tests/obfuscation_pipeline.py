# test the obfuscation pipeline on Zachary's karate club network

import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import networkx as nx

RUNNER = Path(__file__).with_name("site-metrics.js")
SCRIPTS = RUNNER.resolve().parents[1] / "scripts"

G = nx.karate_club_graph()
papers = [[u, v] for u, v, w in G.edges(data="weight", default=1) for _ in range(int(w))]

with tempfile.TemporaryDirectory() as tmp:
    csv_path = Path(tmp) / "karate.csv"
    with csv_path.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["af", "si", "ti", "py"])
        for u, v in papers:
            writer.writerow([
                f"Karate, Member {u}; Karate, Member {v}",
                f"{1000 + u}; {1000 + v}",
                f"Karate paper {u}-{v}",
                2020,
            ])

    subprocess.run(["node", str(SCRIPTS / "build-data.js"), str(csv_path), "--out", tmp], check=True)
    subprocess.run(["node", str(SCRIPTS / "build-nodeinfo.js"), "--force", "--out", tmp], check=True)

    errors = []
    for filename in ["publications.json", "nodeinfo.json"]:
        if "Karate" in (Path(tmp) / filename).read_text(encoding="utf8"):
            errors.append((filename, "plain-text names or titles", "none"))

    output = subprocess.run(
        ["node", str(RUNNER), tmp],
        stdout=subprocess.PIPE,
        encoding="utf8",
        check=True,
    )
    site = json.loads(output.stdout)

# check the basic sizes match up
checks = [
    ("authors", site["network"]["authors"], len(G)),
    ("links", site["network"]["links"], G.number_of_edges()),
    ("publications", site["network"]["publications"], G.size(weight="weight")),
]

# match the site's author IDs back to the original nodes by name
nodes = {s["label"]: s for s in site["nodes"].values()}
close = nx.closeness_centrality(G)
btwn = nx.betweenness_centrality(G, normalized=True)
for n in G:
    s = nodes[f"Karate, Member {n}"]

    # node centrality
    checks += [
        ("node {} degree".format(n), s["degree"], G.degree(n)),
        ("node {} wdegree".format(n), s["wdegree"], G.degree(n, weight="weight")),
        ("node {} close".format(n), s["close"], close[n]),
        ("node {} btwn".format(n), s["btwn"], btwn[n]),
    ]

errors += [(label, a, b) for label, a, b in checks if abs(a - b) > 1e-9]
print("karate through obfuscation: {}".format("FAIL" if errors else "PASS"))
for error in errors:
    print("  {}: got {}, expected {}".format(*error))

sys.exit(1 if errors else 0)
