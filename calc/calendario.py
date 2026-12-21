from collections.abc import Iterable
from datetime import date, timedelta

UM_DIA = timedelta(days=1)


class Calendario:
    """Calendário de dias úteis. Substitui o NETWORKDAYS do Excel e acrescenta feriados.

    ``dias_uteis`` usa 0 = domingo … 6 = sábado (como na base de dados); por omissão segunda a sexta.
    """

    def __init__(self, dias_uteis: Iterable[int] | None = None, feriados: Iterable[date] | None = None):
        self.uteis = set(dias_uteis if dias_uteis is not None else (1, 2, 3, 4, 5))
        if not self.uteis:
            raise ValueError("O calendário precisa de pelo menos um dia útil")
        self.feriados = set(feriados or ())

    def e_util(self, d: date) -> bool:
        # isoweekday: 1 = segunda … 7 = domingo → % 7 dá 0 = domingo.
        return d.isoweekday() % 7 in self.uteis and d not in self.feriados

    def proximo_util(self, d: date) -> date:
        """O próprio dia, se for útil; senão o próximo dia útil."""
        while not self.e_util(d):
            d += UM_DIA
        return d

    def contar_uteis(self, a: date, b: date) -> int:
        """Dias úteis entre a e b, incluindo os dois (como NETWORKDAYS). 0 se b < a."""
        n = 0
        while a <= b:
            if self.e_util(a):
                n += 1
            a += UM_DIA
        return n

    def somar_uteis(self, d: date, n: int) -> date:
        """Avança n dias úteis a partir de d (n pode ser negativo)."""
        passo = UM_DIA if n >= 0 else -UM_DIA
        falta = abs(n)
        while falta > 0:
            d += passo
            if self.e_util(d):
                falta -= 1
        return d


class EixoUteis:
    """Converte entre datas e índices de dias úteis (0 = âncora); os índices negativos também funcionam."""

    def __init__(self, cal: Calendario, inicio: date):
        self.cal = cal
        self.ancora = cal.proximo_util(inicio)
        self._cache: dict[int, date] = {0: self.ancora}

    def data(self, indice: int) -> date:
        if indice not in self._cache:
            self._cache[indice] = self.cal.somar_uteis(self.ancora, indice)
        return self._cache[indice]

    def indice(self, d: date) -> int:
        """Índice do dia útil d, ou do próximo dia útil se d não for útil."""
        u = self.cal.proximo_util(d)
        if u >= self.ancora:
            return self.cal.contar_uteis(self.ancora, u) - 1
        return -(self.cal.contar_uteis(u, self.ancora) - 1)
