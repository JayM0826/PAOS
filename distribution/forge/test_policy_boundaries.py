"""Offline integration checks for the pinned route. / 固定选路的离线集成检查。"""
import unittest
from unittest.mock import patch

from distribution.constellation import machines
from distribution.forge import catalog, policy, record


class RouteBoundaries(unittest.TestCase):
    def test_route_matches_build_plans_and_guest_images(self):
        pins = policy.select(policy.ROUTE)
        self.assertEqual(tuple(pin.endpoint for pin in pins), (*machines.ROLES, "micro"))
        for pin in pins:
            with self.subTest(endpoint=pin.endpoint):
                desktop = pin.endpoint == "desktop"
                micro = pin.endpoint == "micro"
                profile = {"edge": "edge", "micro": "micro"}.get(pin.endpoint, "full")
                plan = catalog.resolve(profile, pin.target, pin.role, "panel" if desktop else "none")
                component = "indicator" if micro else pin.endpoint
                self.assertIn(component, plan["components"])
                self.assertEqual(pin.image, component + (".elf" if micro else ".gz"))
                expected = (pin.image,) if micro else ("vmlinuz", pin.image)
                self.assertEqual(record.OUTPUTS[pin.target, pin.role], expected)

    def test_inflight_change_blocks_each_remaining_step_and_retry(self):
        # PC Live is a valid Full desktop build but cannot replace this guest.
        # PC Live 也是有效的 Full 桌面构建，但不能替换本次运行的来宾。
        pc = catalog.resolve("full", "x86_64-pc", "desktop", "panel")
        desktop, *others = policy.ROUTE
        other = desktop._replace(target=pc["target"], image=record.PC_IMAGE)
        changes = (
            ("_services", (other, *others), "NO_MATCH"),
            ("_policy", policy.LAB._replace(epoch=2), "DENIED"),
            ("_policy", policy.LAB._replace(reports=0), "BUDGET"),
        )
        steps = (
            ("start", ()),
            ("authorize", ("edge",)),
            ("authorize", ("server",)),
            ("decide", (100, 20, "NORMAL")),
            ("authorize", ("micro",)),
            ("confirm", ("ACK 1 NORMAL",)),
            ("authorize", ("desktop",)),
            ("authorize", ("restore",)),
            ("delivered", ()),
        )
        for index, (name, args) in enumerate(steps[1:], 1):
            for field, replacement, reason in changes:
                with self.subTest(step=(name, args), fault=reason):
                    session = policy.Session()
                    for prior, values in steps[:index]:
                        getattr(session, prior)(*values)
                    call = getattr(session, name)
                    # Inject drift only for this call. Restoring the fixture must
                    # never reopen the session. / 故障消失后也不能重开会话。
                    with patch.object(session, field, replacement), self.assertRaisesRegex(ValueError, reason):
                        call(*args)
                    with self.assertRaisesRegex(ValueError, "OUT_OF_ORDER"):
                        call(*args)
