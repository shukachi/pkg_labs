class OpCounter:
    """Счётчик арифметических операций для сравнения алгоритмов."""

    def __init__(self):
        self.mul = 0
        self.div = 0
        self.add = 0
        self.cmp = 0

    def Add(self, mul: int = 0, div: int = 0, add: int = 0, cmp: int = 0) -> None:
        self.mul += mul
        self.div += div
        self.add += add
        self.cmp += cmp

    def Reset(self) -> None:
        self.mul = self.div = self.add = self.cmp = 0

    @property
    def MulDiv(self) -> int:
        return self.mul + self.div
