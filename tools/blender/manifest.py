import json, sys
d = json.load(open(sys.argv[1])); out = open(sys.argv[2], "w", encoding="utf-8")
for m in d["materials"]:
    out.write("mat|%s|%.3f %.3f %.3f|%.2f|%.2f|%.3f %.3f %.3f|%s|%s\n" % (m["name"], *m["color"], m["rough"], m["metal"], *m["emit"], m["base"] or "", m["normal"] or ""))
for i, v in enumerate(d["vapour"]):
    if i % 3 == 0: out.write("vap|%.3f %.3f %.3f|%.3f %.3f %.3f\n" % (*v["p"], *v["f"]))
