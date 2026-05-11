from __future__ import annotations

from typing import Iterable

import pandas as pd


def to_dataframe(records: Iterable[dict]) -> pd.DataFrame:
    return pd.DataFrame(list(records))
