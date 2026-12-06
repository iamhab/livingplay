# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Fase 0 completa: fotografa os dados reais, roda os testes e as medições, confere que nada real mudou e
grava um relatório em bench/resultados/.  Uso: python bench/fase0.py [--rapido] [--sem-testes] [--so grupo,grupo]"""
import hashlib, json, os, platform, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
GROUPS = ["importar", "config", "micro", "fila", "abrir", "gui", "tocar", "capa", "cenario:parado",
          "cenario:tocando_pequena", "cenario:tocando", "cenario:lote"]


def app_is_open():
    path = os.path.join(os.path.expanduser("~"), ".livingplay.lock")
    if not os.path.isfile(path):
        return False
    try:
        with open(path, "r+") as f:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except OSError:
        return True


def real_snapshot():
    """Tamanho e data de tudo que é do Livingplay na pasta real (e o conteúdo dos arquivos pequenos). Só lê."""
    home = os.path.expanduser("~")
    roots = [os.path.join(home, n) for n in os.listdir(home) if n.lower().startswith(".livingplay")]
    roots += [os.path.join(home, n) for n in ("LivingplayCache", "ChromecastPlayerCache", "cookies.txt")]
    try:
        with open(os.path.join(home, ".livingplay.json"), encoding="utf-8") as f:
            custom = json.load(f).get("cache")
        if custom and os.path.dirname(os.path.abspath(custom)) != os.path.abspath(custom):
            roots.append(custom)
    except Exception:
        pass
    out = {}

    def one(p):
        try:
            st = os.stat(p)
            digest = ""
            if st.st_size <= 2_000_000 and p.lower().endswith((".json", ".log", ".txt", ".pause", ".ytdlp", ".old")):
                with open(p, "rb") as f:
                    digest = hashlib.sha256(f.read()).hexdigest()
            out[p] = (st.st_size, st.st_mtime_ns, digest)
        except OSError:
            out[p] = ("ilegível",)
    for r in roots:
        if os.path.isfile(r):
            one(r)
        for base, _, names in os.walk(r):
            for n in names:
                one(os.path.join(base, n))
    return out


def run(args, log, timeout):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    with open(log, "w", encoding="utf-8") as f:
        p = subprocess.Popen(args, cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", errors="replace")
        killer = __import__("threading").Timer(timeout, lambda: subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True) if os.name == "nt" else p.kill())
        killer.start()
        try:
            for line in p.stdout:
                f.write(line)
                print("   " + line.rstrip()[:200], flush=True)
            return p.wait()
        finally:
            killer.cancel()


def main():
    quick = "--rapido" in sys.argv
    only = sys.argv[sys.argv.index("--so") + 1].split(",") if "--so" in sys.argv else None
    if app_is_open():
        print("O Livingplay está aberto. Feche o programa e rode de novo.")
        return 1
    out = os.path.join(HERE, "resultados", time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out)
    print("Resultados em", out)
    before = real_snapshot()
    problems = []
    try:
        if "--sem-testes" not in sys.argv:
            print("\n=== Testes ===", flush=True)
            code = run([sys.executable, os.path.join(REPO, "tests", "_run_all.py"), out], os.path.join(out, "testes-saida.txt"), 3600)
        else:
            code = run([sys.executable, os.path.join(REPO, "tests", "iso26.py")], os.path.join(out, "iso26.log"), 300)
        if code:
            problems.append("o isolamento ou os testes pararam; as medições NÃO foram feitas")
        else:
            for g in GROUPS:
                if only and g not in only:
                    continue
                print(f"\n=== Medição: {g} ===", flush=True)
                args = [sys.executable, os.path.join(HERE, "bench.py"), g, out] + (["--rapido"] if quick else [])
                if run(args, os.path.join(out, f"med-{g.replace(':', '-')}.log"), 3600):
                    problems.append(f"medição {g} falhou (veja o .log)")
            spy = shutil.which("py-spy", path=os.path.dirname(sys.executable))
            if spy and not only:
                print("\n=== py-spy ===", flush=True)
                args = [spy, "record", "--subprocesses", "-r", "100", "-f", "raw", "-o", os.path.join(out, "pyspy-lote.txt"),
                        "--", sys.executable, os.path.join(HERE, "bench.py"), "cenario:lote",
                        os.path.join(out, "pyspy-med"), "--rapido"]
                if run(args, os.path.join(out, "pyspy.log"), 600):
                    problems.append("py-spy não funcionou neste Python (veja pyspy.log)")
    finally:
        after = real_snapshot()
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        report(out, before, changed, problems, quick)
    print("\nPronto. Relatório:", os.path.join(out, "relatorio.md"))
    return 0


def report(out, before, changed, problems, quick):
    md = ["# Livingplay - Fase 0" + (" (modo rápido: só validação)" if quick else ""), "",
          f"- Data: {time.strftime('%Y-%m-%d %H:%M')}", f"- Sistema: {platform.platform()}",
          f"- Python: {platform.python_version()}  ·  núcleos: {os.cpu_count()}", "",
          "## Dados reais",
          f"Arquivos conferidos antes e depois: {len(before)}. " +
          ("**Nenhum mudou.**" if not changed else f"**MUDARAM {len(changed)}:**")]
    md += [f"- {c}" for c in changed[:30]]
    if problems:
        md += ["", "## Problemas"] + [f"- {p}" for p in problems]
    try:
        with open(os.path.join(out, "testes.md"), encoding="utf-8") as f:
            md += ["", f.read()]
    except OSError:
        pass
    md += ["", "## Medições", "", "| Métrica | Mediana | p95 | Unidade | n | Observação |", "|---|---|---|---|---|---|"]
    for g in GROUPS:
        try:
            with open(os.path.join(out, f"med-{g.replace(':', '-')}.json"), encoding="utf-8") as f:
                md += [f"| {r['metrica']} | {r['mediana']} | {r['p95']} | {r['unidade']} | {r['n']} | {r['obs']} |" for r in json.load(f)]
        except OSError:
            pass
    with open(os.path.join(out, "relatorio.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("Dados reais:", "nenhuma mudança" if not changed else f"{len(changed)} arquivo(s) mudaram!", flush=True)


if __name__ == "__main__":
    sys.exit(main())
