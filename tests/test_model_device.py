"""Where the language model runs (translator.device): graphics card, processor, or automatic (2026-12-17).

Measured: an integrated Intel UHD 630 was 5x slower than the processor alone (PLaMo 0.8B, 1.67 s against 0.33 s a
line), and with the default "all layers on the GPU" the runner put the model there on a PC without a graphics card
of its own. Automatic = the graphics card when there is a dedicated one, otherwise the processor."""
import json
import unittest
from unittest import mock

from tests import SCRATCH  # noqa: F401 - sets the private config and cache folders
import config as cfgmod
import hwcheck
import llm
from tests.test_runner_watchdog import RunnerCommand


def pc(vram_gb, dedicated=True):
    gpus = [] if vram_gb is None else [{"name": "Test card", "vendor": "Intel" if not dedicated else "NVIDIA",
                                        "dedicated": dedicated, "vram_mb": int(vram_gb * 1024), "used_mb": 0}]
    return {"gpus": gpus, "ram_gb": 16, "cpu": "Test CPU", "threads": 12}

import settingspages  # noqa: E402
settingspages.SettingsPages.fine = True      # (these look at what is under Fine-tune)


class Device(unittest.TestCase):
    def setUp(self):
        hwcheck._DEDICATED.clear()             # read once per process: each test describes its own PC
        self.addCleanup(hwcheck._DEDICATED.clear)
        self.real = hwcheck.summary
        self.addCleanup(setattr, hwcheck, "summary", self.real)
        self.addCleanup(cfgmod.set, "translator.device", cfgmod.get("translator.device"))
        self.addCleanup(cfgmod.set, "translator.gpu_layers", cfgmod.get("translator.gpu_layers"))

    def layers(self, device, info):
        hwcheck._DEDICATED.clear()             # another PC
        hwcheck.summary = lambda max_age=5.0: info
        cfgmod.set("translator.device", device)
        return llm.gpu_layers()

    def test_processor_means_no_layers_on_any_card(self):
        self.assertEqual(self.layers("cpu", pc(8)), 0)

    def test_graphics_card_puts_the_model_there_even_on_integrated_graphics(self):
        self.assertEqual(self.layers("gpu", pc(8)), 99)
        self.assertEqual(self.layers("gpu", pc(16, dedicated=False)), 99)   # the user asked for it

    def test_automatic_uses_a_dedicated_card_and_otherwise_the_processor(self):
        self.assertEqual(self.layers("auto", pc(4)), 99)
        self.assertEqual(self.layers("auto", pc(16, dedicated=False)), 0)   # integrated: slower than the processor
        self.assertEqual(self.layers("auto", pc(None)), 0)

    def test_the_layer_number_from_the_config_file_still_counts_on_the_card(self):
        cfgmod.set("translator.gpu_layers", 20)
        self.assertEqual(self.layers("gpu", pc(8)), 20)
        self.assertEqual(self.layers("cpu", pc(8)), 0)

    def test_an_old_zero_does_not_keep_the_model_off_a_card_the_user_chose(self):
        # 0 was the old way to say "processor" (the number was in the window until 2026-12-17)
        cfgmod.set("translator.gpu_layers", 0)
        self.assertEqual(self.layers("gpu", pc(8)), 99)

    def test_the_hardware_is_read_once(self):
        calls = []
        hwcheck.summary = lambda max_age=5.0: calls.append(1) or pc(8)
        cfgmod.set("translator.device", "auto")
        for _ in range(5):
            llm.gpu_layers()
        self.assertEqual(len(calls), 1)


class RunnerFollowsTheDevice(RunnerCommand):
    def setUp(self):
        hwcheck._DEDICATED.clear()
        self.addCleanup(hwcheck._DEDICATED.clear)
        self.addCleanup(cfgmod.set, "translator.device", cfgmod.get("translator.device"))

    def test_the_runner_is_started_with_the_chosen_place(self):
        cfgmod.set("translator.device", "cpu")
        cmd = self.command({"flavor": "vulkan"})
        self.assertEqual(cmd[cmd.index("-ngl") + 1], "0")
        cfgmod.set("translator.device", "gpu")
        cmd = self.command({"flavor": "vulkan"})
        self.assertEqual(cmd[cmd.index("-ngl") + 1], "99")

    def test_a_change_of_place_restarts_a_runner_this_lenslate_started(self):
        runner = llm.Runner()
        runner.model, runner.layers = "/x/model.gguf", 99
        cfgmod.set("translator.device", "cpu")
        stopped = []
        with mock.patch.object(llm, "port_owner", return_value=None), \
                mock.patch.object(runner, "_serving", return_value="/x/model.gguf"), \
                mock.patch.object(runner, "_stop_locked", side_effect=lambda **k: stopped.append(1)), \
                mock.patch.object(llm, "server_binary", return_value=None):
            with self.assertRaises(RuntimeError):   # no binary here: stops right after deciding to restart
                runner.ensure("/x/model.gguf")
        self.assertEqual(stopped, [1])

    def test_the_same_place_reuses_the_running_model(self):
        runner = llm.Runner()
        runner.model, runner.layers = "/x/model.gguf", 0
        cfgmod.set("translator.device", "cpu")
        with mock.patch.object(llm, "port_owner", return_value=None), \
                mock.patch.object(runner, "_serving", return_value="/x/model.gguf"), \
                mock.patch.object(runner, "_stop_locked") as stop:
            runner.ensure("/x/model.gguf")
        stop.assert_not_called()

    def test_a_change_of_place_also_stops_a_runner_another_lenslate_started(self):
        runner = llm.Runner()                 # this process only reused it: it never started one
        with mock.patch.object(llm, "_read_pid", return_value=4321), \
                mock.patch.object(runner, "_stop_locked") as stop:
            runner.follow_device()
        stop.assert_called_once_with(force_foreign=True)


class OllamaFollowsTheDevice(unittest.TestCase):
    def setUp(self):
        self.addCleanup(cfgmod.set, "translator.device", cfgmod.get("translator.device"))

    def body(self, device):
        cfgmod.set("translator.device", device)
        sent = {}

        class Reply:
            def __enter__(self):
                return iter([json.dumps({"message": {"content": "ok"}, "done": True}).encode()])

            def __exit__(self, *a):
                return False

        def urlopen(req, timeout=None):
            sent.update(json.loads(req.data))
            return Reply()
        with mock.patch.object(llm.urllib.request, "urlopen", side_effect=urlopen), \
                mock.patch.object(llm, "gpu_layers", return_value=0 if device == "cpu" else 99):
            llm._ollama_chat("qwen3:8b", [{"role": "user", "content": "hi"}], 16, 0.0, None, lambda: False)
        return sent["options"]

    def test_processor_tells_ollama_to_keep_the_model_off_the_card(self):
        self.assertEqual(self.body("cpu").get("num_gpu"), 0)

    def test_graphics_card_leaves_ollama_its_own_choice(self):
        self.assertNotIn("num_gpu", self.body("gpu"))


class MemoryCheckCountsTheRightMemory(unittest.TestCase):
    def setUp(self):
        hwcheck._DEDICATED.clear()
        self.addCleanup(hwcheck._DEDICATED.clear)
        self.addCleanup(cfgmod.set, "translator.device", cfgmod.get("translator.device"))
        self.real = hwcheck.summary
        self.addCleanup(setattr, hwcheck, "summary", self.real)
        hwcheck.summary = lambda max_age=5.0: pc(8)

    def test_on_the_processor_the_model_needs_normal_memory_not_graphics_memory(self):
        cfgmod.set("translator.device", "gpu")
        card = hwcheck.preset_needs("balanced", "ja", "English", llm="gemma-4-e2b")
        cfgmod.set("translator.device", "cpu")
        proc = hwcheck.preset_needs("balanced", "ja", "English", llm="gemma-4-e2b")
        self.assertGreater(card["vram_gb"], 1.0)
        self.assertEqual(proc["vram_gb"], 0.0)
        self.assertGreater(proc["ram_gb"], card["ram_gb"] + 1.0)

    def test_a_pc_without_its_own_card_is_told_the_model_runs_on_the_processor(self):
        cfgmod.set("translator.device", "auto")
        for info in (pc(None), pc(16, dedicated=False)):
            text = " ".join(hwcheck.check("balanced", info, "ja", "English", downloads=False,
                                          llm="plamo-3-translate-0.8b"))
            self.assertIn("runs on the processor", text)
        self.assertNotIn("processor", " ".join(hwcheck.check("balanced", pc(8), "ja", "English", downloads=False,
                                                              llm="plamo-3-translate-0.8b")))

    def test_integrated_graphics_chosen_by_hand_gets_a_warning(self):
        cfgmod.set("translator.device", "gpu")
        text = " ".join(hwcheck.check("balanced", pc(16, dedicated=False), "ja", "English", downloads=False,
                                      llm="plamo-3-translate-0.8b"))
        self.assertIn("5x slower", text)

    def test_on_the_processor_setup_picks_the_small_model(self):
        cfgmod.set("translator.device", "cpu")
        self.assertEqual(hwcheck.pick_llm("ja,zh", "English", pc(8))[0], "plamo-3-translate-0.8b")


try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class TranslatorControls(unittest.TestCase):
    """The Translation page: where the model runs, and a model of your own (a GGUF file or an Ollama name)."""

    def setUp(self):
        import gui
        self.app = QApplication.instance() or QApplication(["test"])
        for k in ("translator.kind", "translator.llm_model", "translator.device"):
            self.addCleanup(cfgmod.set, k, cfgmod.get(k))
        cfgmod.set("translator.kind", "llm")
        self.gui = gui

    def window(self):
        win = self.gui.MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(win.set_advanced, False)
        win.set_advanced(True)
        return win

    def keys(self, win):
        from PySide6.QtWidgets import QWidget
        return {getattr(w, "setting_key", None) for _i, _n, page in win.each_page() for w in page.findChildren(QWidget)}

    def test_runs_on_is_next_to_the_model(self):
        self.assertIn("translator.device", self.keys(self.window()))

    def test_the_layer_number_is_left_to_the_config_file(self):
        self.assertNotIn("translator.gpu_layers", self.keys(self.window()))

    def test_a_model_file_of_your_own_can_be_picked(self):
        import os
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "my-translator.Q4_K_M.gguf")
        open(path, "wb").close()
        win = self.window()
        combo = win.llm_combo
        i = combo.findData("__gguf__")
        self.assertGreaterEqual(i, 0)
        with mock.patch("PySide6.QtWidgets.QFileDialog.getOpenFileName", return_value=(path, "")):
            combo.setCurrentIndex(i)
        self.assertEqual(cfgmod.get("translator.llm_model"), path)
        win2 = self.window()                 # shown by its file name afterwards, and kept selected
        cur = win2.llm_combo.currentText()
        self.assertIn("my-translator.Q4_K_M.gguf", cur)
        self.assertNotIn("Ollama", cur)


if __name__ == "__main__":
    unittest.main()
