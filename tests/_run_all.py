# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay)
"""Roda todos os roteiros, um por processo, e grava um relatório.  Uso: python tests/_run_all.py PASTA_DE_SAIDA
No Linux sem tela: xvfb-run -a python tests/_run_all.py saida"""
import json, os, platform, re, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = {"smoke.py": ["120"]}
LIMIT = 420
MARK = "ISOLAMENTO VIOLADO"
KNOWN = {  # limitações já conhecidas: continuam contando como falha, mas ficam anotadas
    "files20.py": "Ctrl+Shift+Tab no Windows",
    "pc10.py": "usa /usr/bin/python3, curl e Playwright",
    "remote12.py": "usa /usr/bin/python3 e Playwright",
    "stress13.py": "lê /proc (só Linux)",
    "test_cache.py": "cria link simbólico (exige privilégio no Windows)",
}


def kill_tree(p):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            os.killpg(p.pid, signal.SIGKILL)
    except Exception:
        p.kill()


def run(name, out):
    t0 = time.time()
    logp = os.path.join(out, name[:-3] + ".log")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONFAULTHANDLER="1", PYTHONUNBUFFERED="1")
    timed = False
    with open(logp, "wb") as f:
        p = subprocess.Popen([sys.executable, os.path.join(HERE, name), *ARGS.get(name, [])], stdout=f,
                             stderr=subprocess.STDOUT, env=env, cwd=os.path.dirname(HERE),
                             start_new_session=os.name != "nt")
        try:
            p.wait(LIMIT)
        except subprocess.TimeoutExpired:
            timed = True
            kill_tree(p)
            p.wait(30)
    with open(logp, encoding="utf-8", errors="replace") as f:
        text = f.read()
    oks = len(re.findall(r"^OK\b", text, re.M))
    bad = [ln[6:].strip()[:160] for ln in text.splitlines() if ln.startswith("FALHOU")]
    m = re.findall(r"RESULTADO\D*(\d+)\s*/\s*(\d+)", text)
    got, total = (int(m[-1][0]), int(m[-1][1])) if m else (oks, oks + len(bad))
    if MARK in text:
        status = "ISOLAMENTO"
    elif timed:
        status = "TEMPO"
    elif not m:  # func2 e stress13 às vezes saem antes de a thread do teste imprimir o resumo (já era assim)
        status = "SEM RESUMO" if p.returncode == 0 and oks and not bad else "ERRO"
    elif got < total or bad or p.returncode:
        status = "FALHOU"
    else:
        status = "PASSOU"
    tail = "" if status == "PASSOU" else "\n".join(text.strip().splitlines()[-8:])
    return {"teste": name, "status": status, "ok": got, "total": total, "codigo": p.returncode,
            "segundos": round(time.time() - t0, 1), "falhas": bad[:12], "fim_do_log": tail,
            "conhecido": KNOWN.get(name, "")}


def main(out):
    os.makedirs(out, exist_ok=True)
    names = sorted(n for n in os.listdir(HERE) if n.endswith(".py") and not n.startswith(("_", "pw_")))
    names.remove("iso26.py")
    names.insert(0, "iso26.py")
    results = []
    for n in names:
        print(f"... {n}", flush=True)
        r = run(n, out)
        results.append(r)
        print(f"    {r['status']}  {r['ok']}/{r['total']}  {r['segundos']} s", flush=True)
        if n == "iso26.py" and r["status"] != "PASSOU" or r["status"] == "ISOLAMENTO":
            print("PARADO: o isolamento não está garantido.", flush=True)
            break
    complete = len(results) == len(names) and not any(r["status"] == "ISOLAMENTO" for r in results)
    with open(os.path.join(out, "testes.json"), "w", encoding="utf-8") as f:
        json.dump({"python": sys.version, "sistema": platform.platform(), "completo": complete,
                   "testes": results}, f, ensure_ascii=False, indent=1)
    md = [f"# Base de testes ({platform.system()}, Python {platform.python_version()})", "",
          "| Roteiro | Estado | OK | Tempo (s) | Observação |", "|---|---|---|---|---|"]
    md += [f"| {r['teste']} | {r['status']} | {r['ok']}/{r['total']} | {r['segundos']} | {r['conhecido']} |" for r in results]
    for r in results:
        if r["status"] != "PASSOU":
            md += ["", f"## {r['teste']}"] + [f"- {x}" for x in r["falhas"]] + ["```", r["fim_do_log"], "```"]
    with open(os.path.join(out, "testes.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    return 0 if complete else 2


if __name__ == "__main__":
    sys.exit(main(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "resultados-testes")))
