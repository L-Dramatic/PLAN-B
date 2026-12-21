"""PLAN-B 公开对话归档。仅处理显式审阅的文件。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from datetime import datetime, timezone, timedelta

from guard import current_turn

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path(".private")
URL = "https://github.com/L-Dramatic/PLAN-B.git"
REF = "refs/heads/main"
IDENT = "PLAN-B Archive <archive" + "@plan-b.invalid>"
INDEX, HAND = "对话记录/INDEX.md", "HANDOFF.md"
PREFIX = "最新对话（北京时间）"
INIT = [".gitignore", "AGENTS.md", "README.md", "CODEX_NEXT.md", "DIALOGUE_SYNC.md",
        "reports/README.md", "tools/archive.py", "tools/guard.py", "tools/test_archive.py"]
PATH = re.compile(r"对话记录/(\d{4}-\d\d-\d\d)/(\d{6})-(b[0-9a-f]{12})\.md")
BJ = timezone(timedelta(hours=8))
RISK = re.compile(
    r"(?i)(?:[a-z]:[\\/](?!/)|/(?:users|home|root|mnt|private|var|tmp)/|\\\\[\w.-]+\\|"
    r"[\w.+-]+@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d)|"
    r"(?:gh[pousr]_|github_pat_|sk-|AKIA)[\w-]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY|"
    r"(?:password|passwd|token|api[_-]?key|secret|authorization|密码|密钥)\s*[:=]\s*\S+|"
    r"bearer\s+[\w.-]{6,}|https?://[^\s)]+[?@]|"
    r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b|"
    r"<(?:system|developer|assistant)>|[\x00-\x08\x0b-\x1f\u202a-\u202e\u2066-\u2069])"
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def scan(s):
    require(not RISK.search(s) and len(s.encode()) < 256000, "敏感内容或文件过大，留本地复审")


def git(*args, optional=False):
    p = subprocess.run(["git", "--no-replace-objects", "-c", "core.quotepath=false", *args],
                       capture_output=True, timeout=90,
                       env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    if optional and p.returncode == 1:
        return ""
    require(p.returncode == 0, "Git " + args[0] + " 失败，请检查权限、网络或仓库状态")
    return p.stdout.decode("utf-8")


def target():
    require(Path(git("rev-parse", "--show-toplevel").strip()).resolve() == ROOT,
            "工作目录错误")
    require(git("symbolic-ref", "HEAD").strip() == REF, "分支错误")
    for flags in ([], ["--push"]):
        require(git("remote", "get-url", *flags, "--all", "origin").splitlines() == [URL],
                "远端错误或不唯一")
    require(git("config", "--bool", "--get", "remote.origin.mirror", optional=True).strip()
            != "true", "拒绝镜像推送")


def head():
    return git("rev-parse", "-q", "--verify", "HEAD", optional=True).strip()


def remote():
    target()
    refs = git("ls-remote", "--refs", "origin")
    if not refs:
        return ""
    require(any(l.endswith("\t" + REF) for l in refs.splitlines()), "远端缺少 main")
    git("fetch", "--no-tags", "--no-recurse-submodules", "origin", REF)
    return git("rev-parse", "FETCH_HEAD").strip()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def parts(path):
    m = PATH.fullmatch(path)
    require(m, "对话路径错误")
    day, hms, key = m.groups()
    stamp = datetime.strptime(day + hms, "%Y-%m-%d%H%M%S")
    return stamp.strftime("%Y-%m-%d %H:%M:%S"), key


def record(key):
    return PRIVATE / "queue" / (key + ".json")


def unpaused():
    require(not (PRIVATE / "PAUSE").exists(), "已暂停")


def prepare(phase, title):
    unpaused()
    target()
    require(re.fullmatch(r"[A-Za-z0-9一-鿿-]{1,20}", phase)
            and re.fullmatch(r"[\w一-鿿 ，、与（）·-]{1,60}", title), "阶段或主题格式错误")
    draft = (PRIVATE / "draft.md").read_text(encoding="utf-8-sig").strip()
    scan(phase + " " + title + "\n" + draft)
    require(all(x in draft for x in ["用户", "Codex", "拟回复", "实验"]), "记录要素不全")
    fingerprint = hashlib.sha256((phase + "\n" + title + "\n" + draft).encode()).hexdigest()
    for f in (PRIVATE / "queue").glob("*.json"):
        old = read(f)
        if old["draft"] == fingerprint:
            print("沿用原记录", old["path"], old["state"])
            return
        require(old["state"] == "verified", "先处理待办")
    base = head()
    require(not git("diff", "--cached", "--name-only"), "已有暂存内容")
    if base:
        require(not git("diff", "--name-only", "HEAD", "--", INDEX, HAND), "索引或交接已修改")
    path = datetime.now(BJ).strftime("对话记录/%Y-%m-%d/%H%M%S-b") + secrets.token_hex(6) + ".md"
    stamp, key = parts(path)
    idx, hand = (Path(p).read_text(encoding="utf-8") for p in [INDEX, HAND])
    require(hand.splitlines()[-1].startswith(PREFIX) and idx.endswith("\n"), "入口格式错误")
    line = f"| {key} | {stamp} | {phase} | [{title}]({path.removeprefix('对话记录/')}) |\n"
    pointer = f"{PREFIX}{stamp} · [{key} · {title}]({path})\n"
    body = f"# {title}\n\n{stamp}（北京时间） · {phase} · {key}\n\n{draft}\n"
    print(path, flush=True)
    save(record(key), dict(path=path, draft=fingerprint, base=base, turn=current_turn(),
                           state="prepared"))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("x", encoding="utf-8", newline="\n") as out:
        out.write(body)
    Path(INDEX).write_bytes((idx + line).encode())
    Path(HAND).write_bytes((hand[:hand.rfind(PREFIX)] + pointer).encode())


def getfile(rev, path):
    if rev is None:
        p = Path(path)
        require(p.resolve() == ROOT / p and p.is_file(), "不是项目普通文件")
        return p.read_text(encoding="utf-8")
    return git("show", rev + ":" + path)


def links(idx, hand, path, body, latest=True):
    stamp, key = parts(path)
    rows = [l for l in idx.splitlines() if l.startswith("| b")]
    require(len({l.split(" | ")[0] for l in rows}) == len(rows), "重复编号")
    row = [l for l in rows if l.startswith(f"| {key} | {stamp} | ")]
    require(len(row) == 1 and (not latest or rows[-1] == row[0]), "索引顺序错误")
    _, _, phase, tail = row[0].split(" | ")
    title = tail.partition("](")[0][1:]
    require(tail == f"[{title}]({path.removeprefix('对话记录/')}) |" and
            body.startswith(f"# {title}\n\n{stamp}（北京时间） · {phase} · {key}\n"), "记录链接错误")
    if latest:
        require(hand.splitlines()[-1] == f"{PREFIX}{stamp} · [{key} · {title}]({path})",
                "交接指针错误")


def files(job):
    return sorted([INDEX, HAND, job["path"]] + ([] if job["base"] else INIT))


def inspect(job, rev=None):
    base, path = job["base"], job["path"]
    data = {p: getfile(rev, p) for p in files(job)}
    for s in data.values():
        scan(s)
    idx, hand = data[INDEX], data[HAND]
    links(idx, hand, path, data[path])
    if base:
        require(idx == getfile(base, INDEX) + idx.splitlines(True)[-1], "索引只能追加一条")
        old = getfile(base, HAND).splitlines(True)
        require(old[-1].startswith(PREFIX) and old[:-1] == hand.splitlines(True)[:-1],
                "交接只能更新最后的对话指针")
        require(not git("ls-tree", base, "--", path), "禁止覆盖旧记录")
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def message(job):
    kind = "docs: 同步脱敏对话" if job["base"] else "init: 建立 PLAN-B 协作规范与首次对话"
    return kind + " " + parts(job["path"])[1]


def staged(job):
    require(sorted(git("diff", "--cached", "--name-only", "-z").strip("\0").split("\0"))
            == files(job), "暂存清单不符")
    git("diff", "--cached", "--check")
    for l in git("ls-files", "-s", "--", *files(job)).splitlines():
        require(l.startswith("100644 "), "文件模式错误")
    return inspect(job, "")


def stage(job):
    unpaused()
    require(head() == job["base"], "本地基线变化")
    digest = inspect(job)
    for role in ("AUTHOR", "COMMITTER"):
        require(git("var", "GIT_" + role + "_IDENT").startswith(IDENT + " "), "提交身份不符")
    if not git("diff", "--cached", "--name-only"):
        git("add", "--", *files(job))
    require(staged(job) == digest, "暂存与工作区不符")
    print(IDENT, message(job))
    print(git("diff", "--cached", "--no-ext-diff", "--no-textconv"))
    print("审阅摘要", digest)


def audit(job, sha, review):
    expected = [sha] + ([job["base"]] if job["base"] else [])
    require(git("rev-list", "--parents", "-1", sha).split() == expected, "存在额外提交")
    names = git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z", sha)
    require(sorted(names.strip("\0").split("\0")) == files(job), "提交清单不一致")
    meta = git("show", "-s", "--format=%an <%ae>%n%cn <%ce>%n%B", sha).strip()
    require(meta == "\n".join([IDENT, IDENT, message(job)]), "提交元数据错误")
    require(inspect(job, sha) == review, "提交内容变化")
    require(git("rev-parse", sha + "^{tree}").strip() == job["tree"], "提交树不符")


def verify(path, tip, sha):
    require(tip and sha and re.fullmatch("[0-9a-f]{40}", sha), "缺远端或提交")
    git("merge-base", "--is-ancestor", sha, tip)
    body = getfile(sha, path)
    links(getfile(sha, INDEX), getfile(sha, HAND), path, body)
    idx, hand = getfile(tip, INDEX), getfile(tip, HAND)
    require(getfile(tip, path) == body, "远端记录变化")
    links(idx, hand, path, body, False)
    last = "对话记录/" + idx.splitlines()[-1].split("](")[-1].removesuffix(") |")
    parts(last)
    links(idx, hand, last, getfile(tip, last))
    print("已核验 main", tip, "归档提交", sha, path)


def publish(job, review, queue):
    unpaused()
    tip, local, base = remote(), head(), job["base"]
    if not job.get("tree"):
        require(tip == local == base, "存在未同步提交或远端已变化")
        require(review == staged(job) == inspect(job), "审阅摘要不符")
        job.update(tree=git("write-tree").strip(), review=review)
        save(queue, job)
    require(review == job["review"], "重试摘要不符")
    sha = job.get("sha")
    if not sha and local == base:
        require(tip == base and staged(job) == inspect(job) == review, "基线或内容已变化")
        require(git("write-tree").strip() == job["tree"], "暂存树变化")
        unpaused()
        git("commit", "-m", message(job))
        local = head()
    sha = sha or local
    audit(job, sha, review)
    job.update(sha=sha)
    save(queue, job)
    if tip == base:
        require(local == sha, "本地分支变化")
        require(remote() == base, "远端并发变化")
        target()
        unpaused()
        git("push", "--no-follow-tags", "--recurse-submodules=no", "origin", sha + ":" + REF)
        tip = remote()
    verify(job["path"], tip, sha)
    job.update(state="verified", main=tip, checked=datetime.now(BJ).isoformat())
    save(queue, job)
    if job["turn"]:
        save(PRIVATE / "turns" / (job["turn"] + ".json"), {"state": "verified", "sha": sha})


def run(action, path, review=None):
    queue = record(parts(path)[1])
    job = read(queue)
    require(job["path"] == path, "待办标识不匹配")
    try:
        target()
        if job["state"] == "verified":
            verify(path, remote(), job["sha"])
        elif action == "check":
            print(files(job), inspect(job))
        elif action == "stage":
            stage(job)
        else:
            publish(job, review, queue)
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        if action != "check" and job["state"] != "verified":
            job["state"] = str(e) if type(e) is ValueError else "本地操作异常或超时"
            save(queue, job)
        raise


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status")
    p = sub.add_parser("prepare")
    p.add_argument("phase")
    p.add_argument("title")
    for name in ["check", "stage", "publish", "verify"]:
        p = sub.add_parser(name)
        p.add_argument("path")
        if name == "publish":
            p.add_argument("--review", required=True)
        if name == "verify":
            p.add_argument("sha")
    a = parser.parse_args()
    if a.action == "status":
        print("暂停", (PRIVATE / "PAUSE").exists(), "当前回合已登记", bool(current_turn()))
        for f in (PRIVATE / "queue").glob("*.json"):
            j = read(f)
            if j["state"] != "verified":
                print(j["path"], j["state"], j.get("sha", "未提交"))
        print("未闭合回合（含当前）", sum(read(f)["state"] != "verified"
              for f in (PRIVATE / "turns").glob("*.json")))
        target()
    elif a.action == "prepare":
        prepare(a.phase, a.title)
    elif a.action == "verify":
        parts(a.path)
        verify(a.path, remote(), a.sha)
    else:
        run(a.action, a.path, getattr(a, "review", None))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired, KeyError) as err:
        sys.exit(str(err) if type(err) is ValueError else "操作异常，请检查本地待办及文件状态")
