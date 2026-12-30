from smudge.api import all_routes

todo = [r for r in all_routes() if r.handler is None]
for r in todo:
    print(f"{r.method:6} {r.pattern}")
print(f"{len(todo)} of {len(all_routes())} routes not built yet")
