import os, re, shutil, sys
src, dst = sys.argv[1], sys.argv[2]
shutil.rmtree(dst, ignore_errors=True)
os.makedirs(dst)
shutil.copytree(os.path.join(src, "_next/static"), os.path.join(dst, "nx/static"))
shutil.copy(os.path.join(src, "index.html"), os.path.join(dst, "index.html"))
for dp, _, fs in os.walk(os.path.join(dst, "nx/static/media")):
    for f in fs:
        if any(x in f for x in ("vietnamese", "cyrillic", "greek")):
            os.remove(os.path.join(dp, f))
for dp, _, fs in os.walk(dst):
    for f in fs:
        p = os.path.join(dp, f)
        if not f.endswith((".html", ".js", ".css")):
            continue
        s = open(p, encoding="utf-8").read()
        t = s
        if f.endswith(".css"):
            t = re.sub(r"url\((?:\./)?_next/static/media/", "url(../media/", t)
        t = t.replace("./_next/", "./nx/").replace('"/_next/', '"./nx/')
        if t != s:
            open(p, "w", encoding="utf-8").write(t)
print(sum(len(fs) for _, _, fs in os.walk(dst)), "files")
