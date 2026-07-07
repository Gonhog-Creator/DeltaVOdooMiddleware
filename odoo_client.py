import xmlrpc.client

from activity_log import log_activity
from config import Config


class OdooClient:
    def __init__(self):
        self.url = Config.ODOO_URL
        self.db = Config.ODOO_DB
        self.username = Config.ODOO_USER
        self.password = Config.ODOO_PASSWORD
        self._uid = None
        self._common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common")
        self._models = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object")

    @property
    def uid(self):
        if self._uid is None:
            self._uid = self._common.authenticate(self.db, self.username, self.password, {})
        return self._uid

    def version(self):
        return self._common.version()

    def execute_kw(self, model, method, args, kwargs=None):
        result = self._models.execute_kw(
            self.db, self.uid, self.password, model, method, args, kwargs or {}
        )
        log_activity(
            direction="outbound",
            entity_type=model,
            method=method.upper(),
            summary=f"{method} on {model}",
        )
        return result

    def search_read(self, model, domain, fields=None, limit=None):
        kwargs = {}
        if fields:
            kwargs["fields"] = fields
        if limit:
            kwargs["limit"] = limit
        return self.execute_kw(model, "search_read", [domain], kwargs)

    def read(self, model, ids, fields=None):
        kwargs = {"fields": fields} if fields else {}
        return self.execute_kw(model, "read", [ids], kwargs)

    def create(self, model, values):
        return self.execute_kw(model, "create", [values])

    def write(self, model, ids, values):
        return self.execute_kw(model, "write", [ids, values])

    def health_check(self):
        try:
            version = self.version()
            connected = bool(self.uid)
            return {"connected": connected, "version": version.get("server_version")}
        except Exception as e:
            return {"connected": False, "error": str(e), "version": None}


odoo_client = OdooClient()
