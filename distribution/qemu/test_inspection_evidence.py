"""Synthetic host checks for guest inspection / 访客查询的宿主机合成测试。"""

from copy import deepcopy
import unittest

from inspection_evidence import check_inspection


class InspectionTest(unittest.TestCase):
    def setUp(self):
        self.system = dict(arch="x86_64", uid=65534, cpu_count=1,
                           mem_total_kib=524288, mem_available_kib=400000,
                           state_total_kib=65536, state_available_kib=0)
        self.capability = dict(domain_id="domain:demo", capability_id="cap:mock-temperature",
                               provider_id="principal:mock-sensor", version="1.0.0")
        self.service = dict(mode="LOCAL_SIMULATION_ONLY", capabilities=[self.capability])
        self.counters = dict(consumed_calls=1, completed_invocations=1,
                             audit_records=3, revoked_grants=0)
        self.status = dict(self.counters, mode="LOCAL_SIMULATION_ONLY", grants=1,
                           runs=1, storage={"version": 1})
        self.record = dict(before=self.status, system=self.system, service=self.service,
                           after=deepcopy(self.status), arch="x86_64")

    def reject(self, **changes):
        with self.subTest(changes=changes), self.assertRaises(RuntimeError):
            check_inspection(**(self.record | changes))

    def test_valid_snapshots(self):
        for arch in ("x86_64", "aarch64"):
            for status in (self.counters, self.status, dict(self.status, revoked_grants=1)):
                with self.subTest(arch=arch, status=status):
                    check_inspection(status, dict(self.system, arch=arch), self.service,
                                     deepcopy(status), arch)
        check_inspection(self.status, dict(self.system, cpu_count=2, mem_available_kib=0,
                                           state_available_kib=65536),
                         self.service, deepcopy(self.status), "x86_64")

    def test_malformed_records(self):
        for name in ("before", "system", "service", "after"):
            for value in (None, [], {}, "rejected"):
                self.reject(**{name: value})

    def test_guest_identity_and_fields(self):
        self.reject(arch="aarch64")
        self.reject(arch="unknown", system=dict(self.system, arch="unknown"))
        for uid in (0, 65533, 65535):
            self.reject(system=dict(self.system, uid=uid))
        self.reject(system=dict(self.system, extra=0))
        for key in self.system:
            missing = self.system.copy()
            del missing[key]
            self.reject(system=missing)

    def test_resource_integers_and_capacity(self):
        for key, value in self.system.items():
            if key != "arch":
                for bad in (True, False, str(value), float(value), None, -1, 2**63):
                    self.reject(system=self.system | {key: bad})
        self.reject(system=dict(self.system, cpu_count=0))
        for resource in ("mem", "state"):
            total = f"{resource}_total_kib"
            available = f"{resource}_available_kib"
            self.reject(system=self.system | {total: 0, available: 0})
            self.reject(system=self.system | {available: self.system[total] + 1})

    def test_registry_shape_and_local_sentinel(self):
        self.reject(service=dict(self.service, mode="LIVE"))
        self.reject(service=dict(self.service, authorized=True))
        self.reject(service=dict(capabilities=[self.capability]))
        for entries in (None, self.capability, [], [None], [self.capability] * 2,
                        [dict(self.capability, healthy=True)]):
            self.reject(service=dict(self.service, capabilities=entries))
        for key in self.capability:
            missing = self.capability.copy()
            del missing[key]
            for entry in (missing, self.capability | {key: "other"}, self.capability | {key: 1}):
                self.reject(service=dict(self.service, capabilities=[entry]))

    def test_matching_invalid_status(self):
        for key in self.counters:
            missing = self.status.copy()
            del missing[key]
            self.reject(before=missing, after=deepcopy(missing))
        for key in (*self.counters, "grants", "runs"):
            for bad in (False, True, -1, 2**63, None, "1", 1.0):
                status = self.status | {key: bad}
                self.reject(before=status, after=deepcopy(status))
        for change in (dict(mode="LIVE"), dict(storage=[]), dict(revoked_grants=2),
                       dict(extra=0)):
            status = self.status | change
            self.reject(before=status, after=deepcopy(status))

    def test_status_must_remain_identical(self):
        for key in (*self.counters, "grants", "runs"):
            value = self.status[key]
            for changed in (value + 1, float(value), bool(value)):
                self.reject(after=self.status | {key: changed})
        self.reject(after=self.counters)
        self.reject(after=dict(self.status, extra=0))
        self.reject(after=dict(self.status, mode="LIVE"))
        for version in (2, True):
            self.reject(after=dict(self.status, storage={"version": version}))


if __name__ == "__main__":
    unittest.main()
