"""The model runner's watchdog shell: the server ends with lenslate (also after kill -9) and on stop()."""
import os
import subprocess
import sys
import time
import unittest

from tests import linux_only, ROOT  # noqa: F401
import llm


def alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:   # a zombie counts as gone
        return open("/proc/%d/stat" % pid).read().split(")")[-1].split()[0] != "Z"
    except OSError:
        return False


def child_of(pid):
    for _ in range(50):
        out = subprocess.run(["ps", "-o", "pid=", "--ppid", str(pid)], capture_output=True, text=True).stdout.split()
        if out:
            return int(out[0])
        time.sleep(0.05)
    return None


def watchdog(parent_pid, *cmd):
    return subprocess.Popen(["sh", "-c", llm.WATCHDOG, "lenslate-runner", str(parent_pid)] + list(cmd))


@linux_only("the watchdog shell; Windows ends the runner itself (test_plat)")
class Watchdog(unittest.TestCase):
    def test_server_ends_when_lenslate_is_killed(self):
        parent = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1000)"])
        wd = watchdog(parent.pid, "sleep", "1000")
        server = child_of(wd.pid)
        self.assertTrue(llm._is_runner(wd.pid))
        parent.kill()
        parent.wait()
        wd.wait(5)
        self.assertFalse(alive(server))

    def test_terminate_stops_the_server_at_once(self):
        wd = watchdog(os.getpid(), "sleep", "1000")
        server = child_of(wd.pid)
        t = time.time()
        wd.terminate()
        wd.wait(5)
        self.assertLess(time.time() - t, 2)
        time.sleep(0.1)
        self.assertFalse(alive(server))

    def test_watchdog_exits_with_the_server(self):
        self.assertEqual(watchdog(os.getpid(), "sh", "-c", "exit 3").wait(5), 3)

    def test_stale_pid_is_not_a_runner(self):
        self.assertFalse(llm._is_runner(os.getpid()))



class RunnerCommand(unittest.TestCase):
    def command(self, info):
        from unittest import mock
        runner = llm.Runner()
        proc = mock.Mock()
        proc.poll.return_value = 1                  # "exited": ensure() stops right after starting it
        import hwcheck   # a fixed PC with a graphics card of its own (Runs on = automatic reads the hardware)
        card = {"gpus": [{"vendor": "NVIDIA", "name": "Test", "dedicated": True, "vram_mb": 8192, "used_mb": 0}]}
        with mock.patch.object(llm, "port_owner", return_value=None), \
                mock.patch.object(hwcheck, "summary", return_value=card), \
                mock.patch.object(runner, "_serving", return_value=None), \
                mock.patch.object(llm, "server_binary", return_value="/x/llama-server"), \
                mock.patch.object(llm, "runtime_info", return_value=info), mock.patch.object(llm.plat, "tie"), \
                mock.patch.object(llm.subprocess, "Popen", return_value=proc) as popen:
            with self.assertRaises(RuntimeError):
                runner.ensure("/x/model.gguf")
        runner.proc = None
        return popen.call_args[0][0]


class VulkanPromptChunks(RunnerCommand):
    """Vulkan compiles new shaders for the first prompt over 64 tokens in one piece: long lines of dialogue waited
    7-12 s for their translation (Everlasting Summer, 2026-12-16). In 64-token chunks they take 0.1 s."""

    def test_vulkan_reads_the_prompt_in_chunks(self):
        cmd = self.command({"flavor": "vulkan"})
        self.assertEqual(cmd[cmd.index("-ub") + 1], "64")

    def test_the_processor_build_is_left_alone(self):
        self.assertNotIn("-ub", self.command({"flavor": "cpu"}))
        self.assertNotIn("-ub", self.command(None))


class NoPromptCacheInRam(RunnerCommand):
    """llama-server keeps up to 8 GB of old prompts in normal memory by default: the runner grew to 3.0 GB with
    PLaMo 2B and 8.7 GB with Qwen3.5 4B (performance test 2026-12-16). Turned off: the same speed, 1.0 / 2.2 GB."""

    def test_the_runner_keeps_no_prompts_in_ram(self):
        for info in ({"flavor": "vulkan"}, {"flavor": "cpu"}, None):
            cmd = self.command(info)
            self.assertEqual(cmd[cmd.index("--cache-ram") + 1], "0")


if __name__ == "__main__":
    unittest.main()
