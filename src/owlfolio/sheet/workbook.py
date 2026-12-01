from openpyxl import Workbook

from .context import new_build


def build_workbook(*, sample: bool = False) -> Workbook:
    return new_build(sample=sample).wb
