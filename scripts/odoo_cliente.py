"""Cliente de Odoo de SOLO LECTURA (JSON-RPC)."""
import json, os, urllib.request
URL = os.environ.get("ODOO_URL", "https://bwcomunicacion.odoo.com").rstrip("/")
DB, USER, KEY = os.environ["ODOO_DB"], os.environ["ODOO_USER"], os.environ["ODOO_API_KEY"]
# Lista cerrada: nunca se puede crear, modificar ni borrar.
PERMITIDOS = {"search_count", "fields_get", "read_group", "search_read", "read"}

def rpc(service, method, args):
    body = json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1,
                       "params": {"service": service, "method": method, "args": args}}).encode()
    req = urllib.request.Request(URL + "/jsonrpc", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        out = json.load(r)
    if out.get("error"):
        d = out["error"].get("data", {})
        raise RuntimeError(d.get("message") or out["error"].get("message"))
    return out["result"]

UID = None
def login():
    global UID
    UID = rpc("common", "authenticate", [DB, USER, KEY, {}])
    if not UID: raise RuntimeError("Autenticacion rechazada")
    return UID

def leer(modelo, metodo, args, kw=None):
    if metodo not in PERMITIDOS:
        raise RuntimeError("Metodo no permitido (solo lectura): " + metodo)
    return rpc("object", "execute_kw", [DB, UID or login(), KEY, modelo, metodo, args, kw or {}])

def todo(modelo, dominio, campos, ctx=None, lote=2000):
    """search_read paginado."""
    out, off = [], 0
    while True:
        kw = {"fields": campos, "limit": lote, "offset": off, "order": "id"}
        if ctx: kw["context"] = ctx
        r = leer(modelo, "search_read", [dominio], kw)
        out += r
        if len(r) < lote: return out
        off += lote
