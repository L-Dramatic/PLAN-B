"""仅在临时仓库运行。测试替换目标常量，禁止网络协议。"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import archive as a
import guard


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        temp = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        home = temp / "work"
        home.mkdir()
        stack.enter_context(contextlib.chdir(home))
        stack.enter_context(patch.dict(os.environ, GIT_ALLOW_PROTOCOL="file",
                                     GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                                     CODEX_THREAD_ID="fiction"))
        stack.enter_context(patch.object(a, "ROOT", home))
        stack.enter_context(patch.object(guard, "ROOT", home))
        stack.enter_context(patch.object(guard, "STATE", home / ".private"))
        stack.enter_context(patch.object(a, "URL", (temp / "remote.git").as_posix()))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        a.git("init", "--bare", "-b", "main", a.URL)
        a.git("init", "-b", "main")
        a.git("remote", "add", "origin", a.URL)
        a.git("config", "user.name", "PLAN-B Archive")
        a.git("config", "user.email", "archive" + "@plan-b.invalid")
        for p in a.INIT:
            Path(p).parent.mkdir(parents=True, exist_ok=True)
            Path(p).write_bytes(b"sample\n")
        Path(a.INDEX).parent.mkdir()
        Path(a.INDEX).write_bytes(b"index\n")
        Path(a.HAND).write_bytes((a.PREFIX + "待初始化\n").encode())
        a.PRIVATE.mkdir()
        self.event = dict(hook_event_name="UserPromptSubmit", session_id="fiction",
                          turn_id="first", cwd=str(home))
        guard.handle(self.event)

    def create(self, title="归档验收"):
        (a.PRIVATE / "draft.md").write_text("用户提问，Codex 拟回复。本次无实验。", encoding="utf-8")
        a.prepare("INIT", title)
        queue = [i for i in (a.PRIVATE / "queue").glob("*.json") if a.read(i)["state"] != "verified"]
        self.assertEqual(len(queue), 1)
        job = a.read(queue[0])
        self.path = job["path"]
        self.job = job
        self.review = a.inspect(job)

    def test_risks(self):
        for s in ["x" + "@example.org", "Z" + ":/fake", "ghp" + "_" + "x"*30,
                  "https" + "://example.invalid/?sig=x", "token" + "=fake", "138" + "0"*8,
                  "12345678" + "-1234"*3 + "-123456789012", "sk" + "-abc123456789"]:
            with self.assertRaises(ValueError):
                a.scan(s)
        a.scan("本次无实验。已脱敏。")

    def test_no_collateral_or_bad_target(self):
        self.create()
        Path("other").write_bytes(b"local")
        a.git("add", "--", "other")
        with self.assertRaisesRegex(ValueError, "暂存清单"):
            a.run("stage", self.path)
        self.assertEqual(a.git("diff", "--cached", "--name-only").strip(), "other")
        a.git("remote", "set-url", "--push", "origin", "wrong.git")
        with self.assertRaisesRegex(ValueError, "远端错误"):
            a.run("publish", self.path, self.review)
        self.assertFalse(a.head())

    def test_links_and_pause(self):
        self.create()
        for f in [a.HAND, a.INDEX]:
            old = Path(f).read_bytes()
            Path(f).write_bytes(old.replace(b".md", b".txt"))
            with self.assertRaises(ValueError):
                a.run("check", self.path)
            Path(f).write_bytes(old)
        (a.PRIVATE / "PAUSE").touch()
        with self.assertRaisesRegex(ValueError, "暂停"):
            a.run("stage", self.path)
        self.assertIsNone(guard.handle(dict(self.event, hook_event_name="Stop")))

    def test_stop_once(self):
        event = dict(self.event, hook_event_name="Stop")
        self.assertIsNone(guard.handle(dict(event, stop_hook_active=True)))
        self.assertIsNone(guard.handle(dict(event, agent_id="child")))
        self.assertEqual(guard.handle(event)["decision"], "block")
        self.assertIsNone(guard.handle(event))
        self.assertEqual(guard.handle(dict(event, turn_id="second"))["decision"], "block")

    def test_process_boundary(self):
        script = Path("tools/guard.py")
        shutil.copyfile(guard.__file__, script)

        def invoke(kind):
            event = dict(self.event, hook_event_name=kind, turn_id="second",
                         prompt="DUMMY_TEXT", last_assistant_message="DUMMY_TEXT")
            return subprocess.run([sys.executable, "-I", str(script)], check=True,
                                  input=json.dumps(event).encode(), capture_output=True).stdout

        self.assertFalse(invoke("UserPromptSubmit"))
        self.assertEqual(json.loads(invoke("Stop"))["decision"], "block")
        self.assertFalse(invoke("Stop"))
        for f in a.PRIVATE.rglob("*"):
            if f.is_file():
                self.assertNotIn(b"DUMMY_TEXT", f.read_bytes())

    def test_unpublished_history(self):
        self.create()
        a.run("stage", self.path)
        a.git("commit", "-m", "unapproved")
        with self.assertRaisesRegex(ValueError, "存在未同步提交"):
            a.run("publish", self.path, self.review)
        self.assertFalse(a.remote())

    def test_change_after_review(self):
        self.create()
        a.run("stage", self.path)
        with Path(self.path).open("ab") as f:
            f.write(b"changed\n")
        with self.assertRaisesRegex(ValueError, "审阅摘要"):
            a.run("publish", self.path, self.review)
        self.assertFalse(a.head())

    def test_recovery_and_followup(self):
        self.create()
        first = self.path
        Path("unrelated").write_bytes(b"local")
        a.run("stage", first)
        original = a.git

        def offline(command, *args, **kwargs):
            if command == "push":
                raise ValueError("模拟离线")
            return original(command, *args, **kwargs)

        with patch.object(a, "git", offline), self.assertRaisesRegex(ValueError, "模拟离线"):
            a.run("publish", first, self.review)
        sha = a.head()
        self.assertTrue(sha)
        self.assertFalse(a.remote())
        self.assertNotIn("unrelated", a.git("ls-tree", "-r", "--name-only", sha))
        a.run("publish", first, self.review)
        self.assertEqual(a.remote(), sha)
        self.assertIsNone(guard.handle(dict(self.event, hook_event_name="Stop")))
        a.prepare("INIT", "归档验收")
        a.run("publish", first, self.review)
        self.assertEqual(a.head(), sha)
        guard.handle(dict(self.event, turn_id="second"))
        self.create("普通问答")
        a.run("stage", self.path)
        with self.assertRaisesRegex(ValueError, "审阅摘要"):
            a.run("publish", self.path, "wrong")
        self.assertEqual(a.head(), sha)

        def lost_reply(command, *args, **kwargs):
            result = original(command, *args, **kwargs)
            if command == "push":
                raise ValueError("模拟回执丢失")
            return result

        with patch.object(a, "git", lost_reply), self.assertRaisesRegex(ValueError, "回执丢失"):
            a.run("publish", self.path, self.review)
        a.run("publish", self.path, self.review)
        tip = a.remote()
        a.verify(first, tip, sha)
        self.assertEqual(a.git("rev-list", "--count", tip).strip(), "2")
        self.assertEqual(sorted(a.git("diff", "--name-only", sha, tip).splitlines()),
                         sorted([a.HAND, a.INDEX, self.path]))
        self.assertEqual(len(list((a.PRIVATE / "queue").glob("*.json"))), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
