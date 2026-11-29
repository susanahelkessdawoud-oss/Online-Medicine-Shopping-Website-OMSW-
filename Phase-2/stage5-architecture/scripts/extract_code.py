"""Reads the OMSW source with ast and writes code_model.json (blueprints with routes, classes with public methods).
IMPL-01 and the pattern diagrams are generated from this file so they match the code."""
import ast, glob, json, os, sys
REPO = os.getcwd()  # run from the Website-Code folder
model = {'blueprints': {}, 'classes': {}, 'functions': {}}
for f in sorted(glob.glob(REPO + '/omsw/**/*.py', recursive=True)):
    rel = os.path.relpath(f, REPO)
    t = ast.parse(open(f).read())
    bps = {}
    for n in t.body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and getattr(n.value.func, 'id', '') == 'Blueprint':
            name = n.value.args[0].value
            pref = next((k.value.value for k in n.value.keywords if k.arg == 'url_prefix'), '')
            bps[n.targets[0].id] = {'name': name, 'prefix': pref, 'module': rel, 'routes': []}
        if isinstance(n, ast.FunctionDef):
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == 'route':
                    bp = d.func.value.id
                    url = d.args[0].value
                    meth = next((k.value for k in d.keywords if k.arg == 'methods'), None)
                    meth = [e.value for e in meth.elts] if meth else ['GET']
                    deco = [ast.unparse(x) for x in n.decorator_list if x is not d and not ast.unparse(x).endswith('.route')]
                    bps[bp]['routes'].append({'fn': n.name, 'url': bps[bp]['prefix'] + url, 'methods': meth, 'guards': deco})
            if not n.name.startswith('_') and not any(isinstance(d, ast.Call) and getattr(d.func, 'attr', '') == 'route' for d in n.decorator_list):
                model['functions'].setdefault(rel, []).append(n.name + '(' + ', '.join(a.arg for a in n.args.args) + ')')
        if isinstance(n, ast.ClassDef):
            meths = []
            for m in n.body:
                if isinstance(m, ast.FunctionDef) and (not m.name.startswith('_') or m.name == '__init__'):
                    args = [a.arg for a in m.args.args if a.arg != 'self']
                    meths.append(f"{m.name}({', '.join(args)})")
            attrs = [ast.unparse(m.target) for m in n.body if isinstance(m, ast.AnnAssign)]
            model['classes'][n.name] = {'module': rel, 'bases': [ast.unparse(b) for b in n.bases], 'methods': meths, 'fields': attrs}
    for v in bps.values():
        model['blueprints'][v['name']] = v
json.dump(model, open(sys.argv[1] if len(sys.argv) > 1 else 'code_model.json', 'w'), indent=1)
print(len(model['blueprints']), 'blueprints,', sum(len(b['routes']) for b in model['blueprints'].values()), 'routes,', len(model['classes']), 'classes')
