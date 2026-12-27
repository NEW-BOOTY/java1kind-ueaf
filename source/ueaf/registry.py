# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Component registry: schema validation, dependency/cycle checks, capability discovery (Gate S9)."""
import json, pathlib
from .errors import ValidationError
REQUIRED = {"id": str, "name": str, "version": str, "api_version": str, "capabilities": list,
            "dependencies": list, "optional_dependencies": list, "permissions": list,
            "resource_limits": dict, "health_checks": list, "configuration_schema": str,
            "supported_platforms": list, "execution_modes": list, "licensing_requirements": list}
class ComponentRegistry:
    def __init__(self):
        self._components = {}
    def validate(self, manifest):
        for key, typ in REQUIRED.items():
            if key not in manifest: raise ValidationError(f"component manifest missing '{key}'")
            if not isinstance(manifest[key], typ): raise ValidationError(f"'{key}' must be {typ.__name__}")
        if not manifest["id"] or not manifest["version"]: raise ValidationError("id and version are required")
        return True
    def register(self, manifest):
        self.validate(manifest)
        cid = manifest["id"]
        for dep in manifest["dependencies"]:
            if dep not in self._components:
                raise ValidationError(f"component {cid} depends on unregistered {dep}")
        self._components[cid] = manifest
        try: self._check_cycles()
        except ValidationError:
            del self._components[cid]; raise
        return cid
    def register_lenient(self, manifest):
        """Register allowing forward dependency references; cycles still rejected.
        Used when loading a directory of manifests in arbitrary order."""
        self.validate(manifest)
        self._components[manifest["id"]] = manifest
        try: self._check_cycles()
        except ValidationError:
            del self._components[manifest["id"]]; raise
        return manifest["id"]
    def unregister(self, cid):
        self._components.pop(cid, None)
    def get(self, cid): return self._components.get(cid)
    def list_ids(self): return sorted(self._components)
    def _check_cycles(self):
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {c: WHITE for c in self._components}
        def visit(node, stack):
            color[node] = GRAY; stack.append(node)
            for dep in self._components[node]["dependencies"]:
                if dep not in self._components: continue
                if color[dep] == GRAY: raise ValidationError(f"circular dependency: {' -> '.join(stack + [dep])}")
                if color[dep] == WHITE: visit(dep, stack)
            stack.pop(); color[node] = BLACK
        for c in list(self._components):
            if color[c] == WHITE: visit(c, [])
    def capabilities(self):
        idx = {}
        for cid, m in self._components.items():
            for cap in m["capabilities"]: idx.setdefault(cap, []).append(cid)
        return idx
    def find_by_capability(self, capability):
        return self.capabilities().get(capability, [])
    def load_directory(self, path):
        loaded = []
        for f in sorted(pathlib.Path(path).rglob("component.json")):
            loaded.append(self.register_lenient(json.loads(f.read_text())))
        # after all loaded, verify hard dependencies exist
        for cid, m in self._components.items():
            for dep in m["dependencies"]:
                if dep not in self._components:
                    raise ValidationError(f"component {cid} depends on unregistered {dep}")
        return loaded
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
