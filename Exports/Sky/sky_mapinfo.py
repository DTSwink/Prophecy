"""Read-only: what /Game/mybasic depends on (sizes) - no map load."""
import os, json, unreal
ar = unreal.AssetRegistryHelpers.get_asset_registry()
opt = unreal.AssetRegistryDependencyOptions(True, True, True, True, True)
seen, stack, total, rows = set(), ["/Game/mybasic"], 0, []
proj = unreal.Paths.project_content_dir()
while stack:
    p = stack.pop()
    if p in seen: continue
    seen.add(p)
    for d in ar.get_dependencies(p, opt) or []:
        d = str(d)
        if d.startswith("/Script") or d in seen: continue
        stack.append(d)
for p in seen:
    if p.startswith("/Game/"):
        f = os.path.join(proj, p[len("/Game/"):]) 
        for ext in (".uasset", ".umap"):
            if os.path.exists(f + ext):
                s = os.path.getsize(f + ext) + (os.path.getsize(f + ".ubulk") if os.path.exists(f + ".ubulk") else 0)
                total += s; rows.append((s, p))
rows.sort(reverse=True)
out = {"packages": len(seen), "game_mb": round(total / 1048576), "top": [(round(s / 1048576, 1), p) for s, p in rows[:40]],
       "sky_related": sorted([p for p in seen if any(k in p.lower() for k in ("sky", "cloud", "fog", "atmos", "sun", "postprocess", "lut"))])}
json.dump(out, open(os.path.join(unreal.Paths.project_saved_dir(), "SkyTest_mapinfo.json"), "w"), indent=1)
unreal.log("SKYMAPINFO done %d packages %d MB" % (len(seen), total // 1048576))
