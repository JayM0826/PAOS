"""Read-only Full report pages. / Full 端只读历史报告分页。"""
from dataclasses import dataclass, field, replace

from . import reports


_FIELDS = ("number", "winner", "desktop_mib", "edge_mib", "desktop_low", "edge_low")


@dataclass(frozen=True, slots=True)
class _View:
    """Newest page first. Page zero denotes no reports. / 最新页为首页，零页表示无记录。"""
    _data: tuple = field(repr=False)
    size: int
    page: int

    @property
    def count(self):
        return len(self._data)

    @property
    def pages(self):
        return (self.count + self.size - 1) // self.size

    @property
    def has_older(self):
        return self.page < self.pages

    @property
    def has_newer(self):
        return self.page > 1

    @property
    def rows(self):
        """Fresh copies of public fields only. / 仅返回可显示字段的独立副本。"""
        if not self.page:
            return ()
        start = (self.page - 1) * self.size
        return tuple(dict(zip(_FIELDS, row)) for row in self._data[start:start+self.size])

    @property
    def current(self):
        """Single-report display adapter. / 单报告页面使用本页第一条。"""
        if not self.page:
            return None
        return dict(zip(_FIELDS, self._data[(self.page - 1) * self.size]))

    def go(self, page):
        if type(page) is not int or not 1 <= page <= self.pages:
            raise IndexError("invalid report page")
        return replace(self, page=page)

    def older(self):
        return self.go(self.page + 1) if self.has_older else self

    def newer(self):
        return self.go(self.page - 1) if self.has_newer else self


def browse(user, *, size=1):
    """Take a verified in-memory snapshot after open_user or publish.
    打开用户存储或发布成功后，从已加载数据建立经核验的只读快照。
    """
    if type(size) is not int or not 1 <= size <= reports.MAX_REPORTS:
        raise ValueError("invalid report page size")
    # Only this boundary knows User's backing fields. Never keep a user, domain,
    # enrollment, raw profile, summary or Core handle in a page.
    # 仅此处接触用户存储内部字段，视图不保留用户、域、登记、原文、摘要或核心句柄。
    if (type(user) is not reports.User or user._blocked is not False
            or getattr(user._book, "role", None) != "desktop"):
        raise reports.ReportError("report history unavailable")
    verified = reports.verify(user._raw, user._domain, user._enrollment, user._book.history)
    data = tuple(tuple(record[key] for key in _FIELDS) for record in reversed(verified))
    return _View(data, size, 1 if data else 0)
