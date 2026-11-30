# Screens are dicts in enigma2: a method named like a dict method breaks them.
import ast, sys, glob
bad = set(dir(dict))
fail = 0
for p in glob.glob(sys.argv[1] + "/**/*.py", recursive=True):
    for c in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
        if isinstance(c, ast.ClassDef) and any(getattr(b, "id", "") in ("Screen", "Setup", "ConfigListScreen", "_Live", "_Sections") for b in c.bases):
            for f in c.body:
                if isinstance(f, ast.FunctionDef) and f.name in bad and not f.name.startswith("__"):
                    print("CLASH", p, c.name, f.name); fail = 1
            # an attribute named like a dict method is as bad: self.items = [] breaks closing the screen
            for n in ast.walk(c):
                if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
                    for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self" and t.attr in bad and not t.attr.startswith("__"):
                            print("CLASH", p, c.name, "self.%s =" % t.attr, "line", n.lineno); fail = 1
print("dict-name check", "FAILED" if fail else "ok")
sys.exit(fail)
