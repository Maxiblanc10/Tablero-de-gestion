"""Prueba de conexion a Odoo. SOLO LECTURA.
Cuenta registros y verifica que existan los campos que usa el tablero.
No imprime ni guarda datos personales ni claves."""
import json, os, sys, urllib.request, datetime

URL = os.environ.get("ODOO_URL", "https://bwcomunicacion.odoo.com").rstrip("/")
DB, USER, KEY = os.environ["ODOO_DB"], os.environ["ODOO_USER"], os.environ["ODOO_API_KEY"]

# Lista cerrada: este proceso nunca puede crear, modificar ni borrar.
PERMITIDOS = {"search_count", "fields_get", "read_group"}

def rpc(service, method, args):
    body = json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1,
                       "params": {"service": service, "method": method, "args": args}}).encode()
    req = urllib.request.Request(URL + "/jsonrpc", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if out.get("error"):
        d = out["error"].get("data", {})
        raise RuntimeError(d.get("message") or out["error"].get("message"))
    return out["result"]

def leer(uid, modelo, metodo, args, kw=None):
    if metodo not in PERMITIDOS:
        raise RuntimeError("Metodo no permitido (solo lectura): " + metodo)
    return rpc("object", "execute_kw", [DB, uid, KEY, modelo, metodo, args, kw or {}])

res = {"fecha": datetime.datetime.utcnow().isoformat() + "Z", "url": URL}
try:
    res["version"] = rpc("common", "version", []).get("server_version")
    try:
        res["bases_disponibles"] = rpc("db", "list", [])
    except Exception as e:
        res["bases_disponibles"] = "no se puede listar: " + str(e)[:120]
    uid = rpc("common", "authenticate", [DB, USER, KEY, {}])
    if not uid:
        raise RuntimeError("Autenticacion rechazada: revisar ODOO_DB, ODOO_USER o la clave")
    res["login"] = "ok"
    D1, D2 = "2026-12-01", "2026-12-31"

    CAMPOS = {
        "account.move": ["invoice_date", "name", "state", "move_type", "partner_id", "invoice_user_id", "amount_total_signed", "invoice_line_ids"],
        "account.move.line": ["product_id", "quantity", "price_subtotal", "sale_line_ids"],
        "project.project": ["name", "partner_id", "user_id", "active"],
        "planning.slot": ["project_id", "employee_id", "allocated_hours", "start_datetime", "end_datetime", "role_id"],
        "account.analytic.line": ["project_id", "employee_id", "unit_amount", "date"],
        "hr.employee": ["name", "department_id", "parent_id", "job_id", "category_ids", "resource_calendar_id"],
    }
    res["campos"] = {}
    for m, cs in CAMPOS.items():
        try:
            f = leer(uid, m, "fields_get", [cs], {"attributes": ["type"]})
            res["campos"][m] = {c: (f[c]["type"] if c in f else "NO EXISTE") for c in cs}
        except Exception as e:
            res["campos"][m] = "ERROR: " + str(e)[:150]

    def cuenta(m, dom):
        try:
            return leer(uid, m, "search_count", [dom])
        except Exception as e:
            return "ERROR: " + str(e)[:150]
    def suma(m, dom, campo):
        try:
            g = leer(uid, m, "read_group", [dom, [campo], []], {"lazy": False})
            return round(g[0].get(campo) or 0, 2) if g else 0
        except Exception as e:
            return "ERROR: " + str(e)[:150]

    res["diciembre_2026"] = {
        "facturas_cliente_no_canceladas": cuenta("account.move", [["move_type", "=", "out_invoice"], ["state", "!=", "cancel"], ["invoice_date", ">=", D1], ["invoice_date", "<=", D2]]),
        "facturas_en_borrador": cuenta("account.move", [["move_type", "=", "out_invoice"], ["state", "=", "draft"], ["invoice_date", ">=", D1], ["invoice_date", "<=", D2]]),
        "turnos_planeacion": cuenta("planning.slot", [["start_datetime", "<=", D2 + " 23:59:59"], ["end_datetime", ">=", D1 + " 00:00:00"]]),
        "turnos_sin_persona": cuenta("planning.slot", [["employee_id", "=", False], ["start_datetime", "<=", D2 + " 23:59:59"], ["end_datetime", ">=", D1 + " 00:00:00"]]),
        "horas_cargadas_registros": cuenta("account.analytic.line", [["date", ">=", D1], ["date", "<=", D2], ["project_id", "!=", False]]),
        "horas_cargadas_total": suma("account.analytic.line", [["date", ">=", D1], ["date", "<=", D2], ["project_id", "!=", False]], "unit_amount"),
        "horas_en_proyecto_sin_cliente": suma("account.analytic.line", [["date", ">=", D1], ["date", "<=", D2], ["project_id", "!=", False], ["project_id.partner_id", "=", False]], "unit_amount"),
    }
    res["totales"] = {"empleados_activos": cuenta("hr.employee", [["active", "=", True]]),
                      "proyectos_activos": cuenta("project.project", [["active", "=", True]])}
except Exception as e:
    res["error"] = str(e)[:300]
    if "bases_disponibles" not in res:
        try: res["bases_disponibles"] = rpc("db", "list", [])
        except Exception as e2: res["bases_disponibles"] = "no se puede listar: " + str(e2)[:120]

os.makedirs("datos", exist_ok=True)
json.dump(res, open("datos/_prueba_odoo.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if res.get("error") else 0)
