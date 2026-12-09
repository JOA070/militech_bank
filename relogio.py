"""Relógio do sistema com avanço simulado (usado para testar a passagem de meses)."""
import calendar
from datetime import date, datetime, timedelta

_deslocamento = timedelta(0)
_marcos = []  # datas em que um mês foi simulado


def agora():
    return datetime.now() + _deslocamento


def hoje():
    return agora().date()


def dias_simulados():
    return _deslocamento.days


def definir_dias_simulados(dias):
    global _deslocamento     #o global permite que a função altere a variável _deslocamento que foi criada fora dela, no início do arquivo.
    _deslocamento = timedelta(days=int(dias))


def marcos():
    return list(_marcos) #usa list para devolver uma nova lista, em vez de entregar diretamente a lista original.


def definir_marcos(datas):
    global _marcos
    _marcos = list(datas)


def avancar_um_mes():
    """Avança o relógio exatamente um mês de calendário (ex.: 15/10 -> 15/11)."""
    global _deslocamento
    atual = hoje()
    ano = atual.year + atual.month // 12
    mes = atual.month % 12 + 1
    dia = min(atual.day, calendar.monthrange(ano, mes)[1])
    _deslocamento += timedelta(days=(date(ano, mes, dia) - atual).days)
    _marcos.append(hoje())
