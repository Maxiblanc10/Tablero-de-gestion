"""Reconocimiento de Odoo: solo NOMBRES de campos y modelos. Sin datos personales."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import odoo_cliente as O
res = {}
try:
    O.login()
    ms = O.leer("ir.model", "search_read", [["|", "|", "|", "|", ["model", "ilike", "planning"], ["model", "ilike", "timesheet"], ["model", "ilike", "project"], ["model", "ilike", "capacity"], ["model", "ilike", "hr.employee"]]], {"fields": ["model", "name"], "order": "model"})
    res["modelos"] = {m["model"]: m["name"] for m in ms}
    res["campos"] = {}
    for m in ["account.move", "account.move.line", "hr.employee", "hr.version", "hr.contract", "planning.slot", "planning.analysis.report", "account.analytic.line", "project.project", "resource.calendar"]:
        try:
            f = O.leer(m, "fields_get", [], {"attributes": ["string", "type", "relation"]})
            res["campos"][m] = {k: [v["string"], v["type"], v.get("relation", "")] for k, v in f.items() if not k.startswith(("message_", "activity_", "website_", "__"))}
        except Exception as e:
            res["campos"][m] = "ERROR: " + str(e)[:120]
except Exception as e:
    res["error"] = str(e)[:300]
os.makedirs("datos/_staging", exist_ok=True)
json.dump(res, open("datos/_staging/descubrimiento_odoo.json", "w"), ensure_ascii=False)
print("modelos:", len(res.get("modelos", {})), "| error:", res.get("error"))
sys.exit(1 if res.get("error") else 0)
