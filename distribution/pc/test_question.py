"""Replay strict QMP transitions without booting / 离线验证按键、回执与截图判据。"""
import unittest

if __package__:
    from . import question_test as q
else:
    import question_test as q


SAMPLE = "id=3 ms=300 total=1024 available=500"
DIALOGUE = {
    "first": ["PC RECEIPT id=1 status=suggest dispatch=1 grants=0 charges=1 reason=system",
              "PC SUGGEST", "PC GUI", "PC CONFIRM"],
    "n": ["PC RECEIPT id=1 status=cancel dispatch=1 grants=0 charges=1 reason=operator",
          "PC CANCEL", "PC GUI", "PC HOME"],
    "a": ["PC RECEIPT id=2 status=suggest dispatch=2 grants=0 charges=2 reason=system",
          "PC SUGGEST", "PC GUI", "PC CONFIRM"],
    "y": ["PC RECEIPT id=2 status=allow dispatch=2 grants=1 charges=2 reason=confirmed",
          "PC READ count=3 source=/proc/meminfo", "PC GUI", "PC RESULT " + SAMPLE],
    "1": ["PC GUI", "PC DEVICE " + SAMPLE],
    "r": ["PC READ count=4 source=/proc/meminfo", "PC GUI",
          "PC DEVICE id=4 ms=400 total=1024 available=511"],
    "0": ["PC GUI", "PC HOME"],
}


class Replay:
    def __init__(self):
        self.sample = dict(id=2, ms=200, total=1024, available=501)
        self.data = {k: list(v) for k, v in DIALOGUE.items()}
        self.history = ["PC READ count=1 source=/proc/meminfo", "PC READ count=2 source=/proc/meminfo"]
        self.current = []
        self.keys = ""

    def lines(self):
        return self.history.copy()

    def key(self, key):
        if self.current:
            raise RuntimeError("leftover marker")
        self.current = list(self.data["first" if not self.keys and key == "a" else key])
        self.keys += key

    def wait(self, prefix):
        if not self.current or not self.current[0].startswith(prefix):
            raise RuntimeError("missing marker")
        line = self.current.pop(0)
        self.history.append(line)
        return line

    def shot(self, name):
        if self.current:
            raise RuntimeError("screenshot before page ready")
        return name


class QuestionTests(unittest.TestCase):
    def test_cancel_confirm_and_reuse(self):
        vm = Replay()
        observation, frames = q.dialogue(vm)
        self.assertEqual(vm.keys, "anay1r0")
        self.assertEqual(observation["refresh"], dict(id=4, ms=400, total=1024, available=511))
        self.assertEqual(observation["result"], observation["manual"])
        self.assertEqual(len(observation["receipts"]), 4)
        self.assertEqual(frames["confirm"], "query-confirm")
        self.assertEqual(frames["result"], "query-result")

    def test_no_hidden_dispatch_or_target_read(self):
        for key in ("first", "n", "a", "y", "1", "r", "0"):
            with self.subTest(key=key):
                vm = Replay()
                vm.data[key].insert(0, "PC READ count=3 source=/proc/meminfo")
                with self.assertRaises(RuntimeError):
                    q.dialogue(vm)
        vm = Replay()
        vm.data["n"][0] = vm.data["n"][0].replace("charges=1", "charges=2")
        with self.assertRaises(RuntimeError):
            q.dialogue(vm)

    def test_reject_wrong_source_clock_or_value(self):
        for key, index, original, changed in (
            ("y", 1, "meminfo", "other"), ("y", 3, "ms=300", "ms=200"),
            ("y", 3, "RESULT", "DEVICE"), ("y", 3, "id=3", "id=03"),
            ("1", 1, "ms=300", "ms=301"), ("1", 1, "500", "501"),
            ("r", 2, "ms=400", "ms=300"), ("r", 2, "id=4", "id=5"),
            ("r", 2, "total=1024", "total=1025"), ("r", 2, "available=511", "available=1025"),
            ("r", 2, "available=511", "available=511 extra")):
            with self.subTest(key=key, changed=changed):
                vm = Replay()
                vm.data[key][index] = vm.data[key][index].replace(original, changed)
                with self.assertRaises(RuntimeError):
                    q.dialogue(vm)

    def test_screen_region_reuse(self):
        from PIL import Image, ImageDraw

        def picture(title, sample):
            image = Image.new("RGB", (200, 120), "#091524")
            draw = ImageDraw.Draw(image)
            draw.rectangle((title, 0, title+20, 20), fill="white")
            draw.rectangle((sample, 60, sample+30, 80), fill="white")
            return image

        def crop(image):
            return image.crop((0, 40, 200, 120))

        frames = dict(first=picture(0, 0), cancel=picture(40, 40), confirm=picture(0, 0),
                      result=picture(80, 80), manual=picture(120, 80), refresh=picture(120, 120))
        marks = q.check_frames(frames, crop)
        self.assertEqual(marks["manual"], marks["result"])
        for key, altered in (("manual", picture(120, 81)), ("manual", frames["result"]),
                             ("refresh", frames["manual"]), ("confirm", frames["cancel"])):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                q.check_frames(frames | {key: altered}, crop)


if __name__ == "__main__":
    unittest.main()
