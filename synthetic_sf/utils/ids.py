from __future__ import annotations

import string

import numpy as np


class SalesforceIdFactory:
    def __init__(self, rng: np.random.Generator) -> None:
        self.rng = rng
        self.alphabet = np.array(list(string.ascii_uppercase + string.ascii_lowercase + string.digits))
        self._seen: set[str] = set()

    def generate(self, prefix: str) -> str:
        while True:
            suffix = "".join(self.rng.choice(self.alphabet, size=15))
            value = f"{prefix}{suffix}"
            if value not in self._seen:
                self._seen.add(value)
                return value
