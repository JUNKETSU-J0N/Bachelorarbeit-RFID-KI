import io
import json
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np
from PIL import Image, JpegImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataset import load_classes
from capture.plans import CAPTURE_CONFIGURATIONS, Task, build_plan
from capture.shortcuts import SpaceCapture
from capture.storage import CaptureStore
from capture.ui import CaptureUI


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="citadel-capture-")
        self.root = Path(self.temp.name)
        self.store = CaptureStore(self.root)
        self.image = Image.fromarray(np.arange(60 * 40 * 3, dtype=np.uint8).reshape(40, 60, 3))
        self.task = Task(1, 2, 5, ((5, 89),), "single")
        self.camera = {"width": 60, "height": 40}

    def tearDown(self):
        self.temp.cleanup()

    def test_jpeg_keeps_size_and_444_and_png_is_exact_same_frame(self):
        result = self.store.save(self.image, self.task, {"distance_cm": 20}, self.camera, png=True)
        jpeg = self.store.directory / result["files"][0]["name"]
        with Image.open(jpeg) as image:
            self.assertEqual(image.size, (60, 40))
            self.assertEqual(JpegImagePlugin.get_sampling(image), 0)
        with Image.open(jpeg.with_suffix(".png")) as image:
            np.testing.assert_array_equal(np.asarray(image), np.asarray(self.image))
        record = json.loads(jpeg.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(record["task"]["placements"], [[5, 89]])
        self.assertEqual(record["encoding"]["quality"], 95)
        self.assertIsNone(record["split"])
        self.assertEqual(record["annotation_status"], "not_annotated")
        self.assertEqual(self.store.count, 1)

    def test_repeated_save_uses_unique_names_without_reencoding_original(self):
        first = self.store.save(self.image, self.task, {}, self.camera)
        path = self.store.directory / first["files"][0]["name"]
        original = path.read_bytes()
        second = self.store.save(self.image, self.task, {}, self.camera)
        self.assertNotEqual(first["files"][0]["name"], second["files"][0]["name"])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(len(list(self.store.directory.glob("*.jpg"))), 2)
        self.assertEqual(len(list(self.store.directory.glob("*.png"))), 0)

    def test_other_session_has_unique_directory(self):
        other = CaptureStore(self.root)
        self.assertNotEqual(other.session_id, self.store.session_id)

    def test_wrong_frame_metadata_does_not_save_anything(self):
        with self.assertRaises(ValueError):
            self.store.save(self.image, self.task, {}, {"width": 10, "height": 10})
        self.assertEqual(list(self.store.directory.iterdir()), [])

    def test_write_failure_rolls_back_only_current_files(self):
        original_open = Path.open

        def fail_metadata(path, *args, **kwargs):
            if path.suffix == ".json":
                raise OSError("disk full")
            return original_open(path, *args, **kwargs)

        with patch.object(Path, "open", fail_metadata):
            with self.assertRaises(OSError):
                self.store.save(self.image, self.task, {}, self.camera, png=True)
        self.assertEqual(self.store.count, 0)
        self.assertEqual(list(self.store.directory.iterdir()), [])


class PlanTests(unittest.TestCase):
    def test_all_configurations_have_valid_slots_and_all_colours(self):
        classes = load_classes()
        for rows, columns in CAPTURE_CONFIGURATIONS:
            plan = build_plan(rows, columns, classes)
            self.assertEqual(len(plan), 1 + 10 * rows * columns + 30)
            self.assertEqual(plan[0].placements, ())
            colours = set()
            for task in plan:
                slots = [slot for slot, _ in task.placements]
                ids = [colour for _, colour in task.placements]
                self.assertEqual(len(slots), len(set(slots)))
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(all(1 <= slot <= rows * columns for slot in slots))
                colours.update(ids)
            self.assertEqual(colours, {item["catalogue_id"] for item in classes})

    def test_position_coverage_balanced_mixes_and_reproducibility(self):
        from collections import Counter

        classes = load_classes()
        original = [dict(item) for item in classes]
        for rows, columns in CAPTURE_CONFIGURATIONS:
            plan = build_plan(rows, columns, classes)
            self.assertEqual(plan, build_plan(rows, columns, classes))
            singles = [task.placements[0] for task in plan if task.kind == "single"]
            expected = {(slot, item["catalogue_id"])
                        for slot in range(1, rows * columns + 1) for item in classes}
            self.assertEqual(set(singles), expected)
            self.assertEqual(len(singles), len(expected))
            mixed = [task for task in plan if task.kind == "mixed"]
            self.assertEqual(Counter(len(task.placements) for task in mixed), {2: 10, 5: 10, 10: 10})
            frequencies = Counter(colour for task in mixed for _, colour in task.placements)
            self.assertEqual(set(frequencies.values()), {17})
            self.assertEqual(len({task.placements for task in mixed}), 30)
        self.assertEqual(classes, original)

    def test_invalid_configuration_rejected(self):
        for rows, columns in ((0, 5), (2, 11), (-2, 3), (4, 5), (6, 3)):
            with self.assertRaises(ValueError):
                build_plan(rows, columns, load_classes())


class ShortcutTests(unittest.TestCase):
    def setUp(self):
        self.callbacks = {}
        self.actions = []
        self.next_timer = 0
        def schedule(delay, callback):
            self.assertEqual(delay, 400)
            self.next_timer += 1
            self.callbacks[self.next_timer] = callback
            return self.next_timer
        self.keys = SpaceCapture(schedule, self.callbacks.pop,
                                 lambda: self.actions.append("single"),
                                 lambda: self.actions.append("double"))

    def expire(self):
        for timer, callback in list(self.callbacks.items()):
            self.callbacks.pop(timer)
            callback()

    def test_single_waits_for_double_window(self):
        self.keys.press()
        self.keys.release()
        self.assertEqual(self.actions, [])
        self.expire()
        self.assertEqual(self.actions, ["single"])

    def test_double_consumes_first_capture(self):
        self.keys.press()
        self.keys.release()
        self.keys.press()
        self.keys.release()
        self.expire()
        self.assertEqual(self.actions, ["double"])

    def test_holding_key_cannot_confirm_or_repeat_capture(self):
        self.keys.press()
        for _ in range(10):
            self.keys.press()
        self.expire()
        self.keys.press()
        self.assertEqual(self.actions, ["single"])
        self.assertEqual(self.callbacks, {})

    def test_separated_presses_are_two_single_captures(self):
        self.keys.press()
        self.keys.release()
        self.expire()
        self.keys.press()
        self.keys.release()
        self.expire()
        self.assertEqual(self.actions, ["single", "single"])

    def test_cancel_does_not_leave_capture_pending(self):
        self.keys.press()
        self.keys.release()
        self.keys.cancel()
        self.expire()
        self.assertEqual(self.actions, [])


class FakeCamera:
    index = 0
    requested_size = (60, 40)

    def snapshot(self):
        return np.zeros((40, 60, 3), dtype=np.uint8)

    def stop(self):
        pass


class UITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="citadel-ui-")
        self.root = tk.Tk()
        self.root.withdraw()
        self.ui = CaptureUI(self.root, Path(self.temp.name))

    def tearDown(self):
        self.ui.close()
        self.temp.cleanup()

    def test_no_camera_or_unconfirmed_setup_cannot_capture(self):
        self.ui.capture()
        self.assertIsNone(self.ui.store)
        self.ui.camera = FakeCamera()
        self.ui.capture()
        self.assertIsNone(self.ui.store)

    def test_capture_uses_actual_frame_and_task_then_next_task_resets_confirmation(self):
        self.ui.camera = FakeCamera()
        self.ui.position = next(index for index, task in enumerate(self.ui.plan)
                                if task.placements == ((5, 89),))
        self.ui.update_task()
        self.assertIn("Khorne Red in Slot 5", self.ui.task_label.cget("text"))
        self.ui.confirmed.set(True)
        self.ui.capture()
        self.assertEqual(self.ui.store.count, 1)
        record = json.loads(next(self.ui.store.directory.glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual(record["task"]["placements"], [[5, 89]])
        self.assertEqual(record["camera"]["width"], 60)
        self.ui.change_task(1)
        self.assertFalse(self.ui.confirmed.get())
        self.assertIsNone(self.ui.store)

    def test_invalid_conditions_do_not_save_and_edits_reset_confirmation(self):
        self.ui.camera = FakeCamera()
        self.ui.distance.set("nan")
        self.ui.confirmed.set(True)
        self.ui.capture()
        self.assertIsNone(self.ui.store)
        self.ui.distance.set("30")
        self.assertFalse(self.ui.confirmed.get())
        self.assertEqual(self.ui.total, 0)

    def test_missing_fresh_frame_is_not_saved_even_when_confirmed(self):
        self.ui.camera = FakeCamera()
        self.ui.confirmed.set(True)
        with patch.object(self.ui.camera, "snapshot", return_value=None):
            self.ui.capture()
        self.assertIsNone(self.ui.store)
        self.assertIn("Kein frisches Kamerabild", self.ui.status.get())

    def test_previous_at_start_does_not_split_existing_series(self):
        self.ui.camera = FakeCamera()
        self.ui.confirmed.set(True)
        self.ui.capture()
        store = self.ui.store
        self.ui.change_task(-1)
        self.assertIs(self.ui.store, store)
        self.assertTrue(self.ui.confirmed.get())


    def space(self):
        event = SimpleNamespace(widget=self.ui.save_button)
        self.assertEqual(self.ui.space_press(event), "break")
        self.assertEqual(self.ui.space_release(event), "break")

    def expire_space(self):
        self.root.after_cancel(self.ui.space_capture.pending)
        self.ui.space_capture._single()

    def test_single_space_requires_confirmation(self):
        self.ui.camera = FakeCamera()
        self.space()
        self.expire_space()
        self.assertEqual(self.ui.total, 0)
        self.assertFalse(self.ui.confirmed.get())
        self.ui.confirmed.set(True)
        self.space()
        self.expire_space()
        self.assertEqual(self.ui.total, 1)

    def test_double_space_confirms_and_saves_exactly_once(self):
        self.ui.camera = FakeCamera()
        self.space()
        self.space()
        self.assertTrue(self.ui.confirmed.get())
        self.assertEqual(self.ui.total, 1)
        self.assertIsNone(self.ui.space_capture.pending)
        record = json.loads(next(self.ui.store.directory.glob("*.json")).read_text(encoding="utf-8"))
        self.assertTrue(record["setup_confirmed_by_user"])

    def test_double_space_still_requires_camera_frame_and_valid_conditions(self):
        self.space()
        self.space()
        self.assertEqual(self.ui.total, 0)
        self.ui.camera = FakeCamera()
        with patch.object(self.ui.camera, "snapshot", return_value=None):
            self.space()
            self.space()
        self.assertEqual(self.ui.total, 0)
        self.ui.distance.set("nan")
        self.space()
        self.space()
        self.assertEqual(self.ui.total, 0)
        self.assertIsNone(self.ui.store)

    def test_input_fields_keep_spaces_and_cancel_pending_shortcut(self):
        self.space()
        for widget_class in ("TEntry", "TCombobox", "Text"):
            event = SimpleNamespace(widget=SimpleNamespace(winfo_class=lambda: widget_class))
            self.assertIsNone(self.ui.space_press(event))
            self.assertIsNone(self.ui.space_release(event))
        self.assertIsNone(self.ui.space_capture.pending)
        self.assertFalse(self.ui.confirmed.get())
        self.assertEqual(self.ui.total, 0)

    def test_context_changes_cancel_pending_capture(self):
        self.ui.camera = FakeCamera()
        for change in (lambda: self.ui.distance.set("30"), lambda: self.ui.change_task(1),
                       self.ui.new_series, self.ui.stop_camera):
            self.ui.confirmed.set(True)
            self.space()
            change()
            self.assertIsNone(self.ui.space_capture.pending)
            self.assertFalse(self.ui.confirmed.get())
        self.assertEqual(self.ui.total, 0)

    def test_new_configuration_has_fifteen_slots_and_181_tasks(self):
        self.ui.configuration.set("3×5")
        self.ui.change_plan()
        self.assertEqual((self.ui.task.rows, self.ui.task.columns), (3, 5))
        self.assertEqual(len(self.ui.plan), 181)


    def test_tk_bindings_prevent_button_action_and_allow_typing_spaces(self):
        self.ui.camera = FakeCamera()
        self.root.deiconify()
        self.ui.save_button.configure(state="normal")
        self.ui.save_button.focus_force()
        self.root.update()
        for _ in range(2):
            self.ui.save_button.event_generate("<KeyPress-space>")
            self.ui.save_button.event_generate("<KeyRelease-space>")
        self.assertEqual(self.ui.total, 1)
        self.assertTrue(self.ui.confirmed.get())
        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)
        entry = next(widget for widget in descendants(self.root)
                     if widget.winfo_class() == "TEntry"
                     and str(widget.cget("textvariable")) == str(self.ui.notes))
        entry.focus_force()
        self.root.update()
        entry.event_generate("<KeyPress-space>")
        entry.event_generate("<KeyRelease-space>")
        self.assertEqual(self.ui.notes.get(), " ")
        self.assertEqual(self.ui.total, 1)
        self.assertFalse(self.ui.confirmed.get())

    def test_focus_change_cancels_pending_single(self):
        self.root.deiconify()
        self.ui.save_button.focus_force()
        self.root.update()
        self.space()
        self.root.focus_force()
        self.root.update()
        self.assertIsNone(self.ui.space_capture.pending)
        self.assertEqual(self.ui.total, 0)

    def test_arrow_navigation_resets_confirmation_and_cancels_capture(self):
        event = SimpleNamespace(widget=self.ui.save_button)
        self.ui.confirmed.set(True)
        self.space()
        self.assertEqual(self.ui.navigate_key(event, 1), "break")
        self.assertEqual(self.ui.position, 1)
        self.assertFalse(self.ui.confirmed.get())
        self.assertIsNone(self.ui.space_capture.pending)
        self.assertEqual(self.ui.total, 0)
        self.ui.navigate_key(event, -1)
        self.assertEqual(self.ui.position, 0)
        self.ui.navigate_key(event, -1)
        self.assertEqual(self.ui.position, 0)
        self.ui.position = len(self.ui.plan) - 1
        self.ui.navigate_key(event, 1)
        self.assertEqual(self.ui.position, len(self.ui.plan) - 1)

    def test_arrow_keys_use_widget_bindings_and_keep_entry_cursor(self):
        self.root.deiconify()
        self.root.focus_force()
        self.root.update()
        self.root.event_generate("<KeyPress-Right>")
        self.assertEqual(self.ui.position, 1)
        self.root.event_generate("<KeyPress-Left>")
        self.assertEqual(self.ui.position, 0)
        entry = tk.Entry(self.root)
        self.ui.bind_space_widgets(entry)
        entry.pack()
        entry.insert(0, "abc")
        entry.focus_force()
        self.root.update()
        entry.icursor(1)
        entry.event_generate("<KeyPress-Right>")
        self.assertEqual(entry.index(tk.INSERT), 2)
        self.assertEqual(self.ui.position, 0)
        for widget_class in ("TEntry", "TCombobox", "Text"):
            event = SimpleNamespace(widget=SimpleNamespace(winfo_class=lambda: widget_class))
            self.assertIsNone(self.ui.navigate_key(event, 1))


if __name__ == "__main__":
    unittest.main()
