from abc import ABC, abstractmethod
import random
from transacao import Transacao
import relogio


class Conta(ABC):
    """Classe abstrata com os dados e operações comuns a qualquer conta."""
    def __init__(self, cliente, agencia, saldo_inicial=0):
        self.cliente = cliente
        self.agencia = agencia
        self.numero_conta = self._gerar_numero()
        self.saldo = float(saldo_inicial)
        self.ultima_movimentacao = relogio.hoje()
        # Histórico: lista de objetos Transacao (composição).
        self.transacoes = []
        if self.saldo > 0:
            self._registrar("DEPOSITO", self.saldo, descricao="Saldo inicial")

    def _registrar(self, tipo, valor, data=None, descricao=""):
        # Cria a Transacao já com o saldo atual (chamar APÓS atualizar o saldo).
        transacao = Transacao(tipo, valor, data, descricao, saldo_apos=self.saldo)
        self.transacoes.append(transacao)
        return transacao

    @staticmethod
    def _gerar_numero():
        # Gera um número aleatório de seis dígitos.
        return random.randint(100000, 999999)

    @property
    @abstractmethod
    def tipo(self):
        # Cada classe filha deve informar seu próprio tipo.
        pass

    def depositar(self, valor, data=None):
        if valor <= 0:
            return False

        self.saldo += valor
        self.ultima_movimentacao = relogio.hoje()
        self._registrar("DEPOSITO", valor, data)
        return True

    def sacar(self, valor, data=None):
        if valor <= 0 or valor > self.saldo:
            return False

        self.saldo -= valor
        self.ultima_movimentacao = relogio.hoje()
        self._registrar("SAQUE", valor, data)
        return True

    def transferir(self, conta_destino, valor, data=None):
        # Verifica se a conta de destino existe e é diferente da origem.
        if conta_destino is None or conta_destino is self:
            return False

        # Verifica se o valor é válido e se existe saldo suficiente.
        if valor <= 0 or valor > self.saldo:
            return False

        # Retira o dinheiro da conta de origem.
        self.saldo -= valor

        # Adiciona o dinheiro na conta de destino.
        conta_destino.saldo += valor

        # Atualiza a data de movimentação das duas contas.
        hoje = relogio.hoje()
        self.ultima_movimentacao = hoje
        conta_destino.ultima_movimentacao = hoje

        # Registra a operação nas duas pontas, com o mesmo instante.
        data = data or relogio.agora()
        self._registrar("TRANSFERENCIA_ENVIADA", valor, data,
                        f"Para conta {conta_destino.numero_conta}")
        conta_destino._registrar("TRANSFERENCIA_RECEBIDA", valor, data,
                                 f"De conta {self.numero_conta}")

        return True

    def consultar_saldo(self):
        return self.saldo

    def __str__(self):
        return f"{self.tipo.title()} nº {self.numero_conta} - R$ {self.saldo:.2f}"


# CLASSE FILHA: CONTA CORRENTE
class ContaCorrente(Conta):

    @property
    def tipo(self):
        return "corrente"


# CLASSE FILHA: CONTA POUPANÇA
class ContaPoupanca(Conta):

    TAXA_MENSAL = 0.01  # Taxa de rendimento de 1% ao mês.

    @property
    def tipo(self):
        return "poupanca"

    def aplicar_rendimento(self):   
        hoje = relogio.hoje()  # data simulada atual
        ultima = self.ultima_movimentacao

        # Calcula a quantidade de meses completos desde a última movimentação.
        meses = (hoje.year - ultima.year) * 12 + hoje.month - ultima.month  #multiplicação por 12 existe para lidar com diferenças entre anos.

        if hoje.day < ultima.day:
            meses -= 1  #Isso impede que o rendimento seja aplicado antes de completar o período.

        # Aplica o rendimento somente se houver meses completos.
        if meses > 0:
            saldo_antes = self.saldo  #depois precisaremos descobrir quanto o saldo aumentou entao guarda o atual
            self.saldo *= (1 + self.TAXA_MENSAL) ** meses #aplicação de juros compostos durante meses e multiplica o saldo atual pelo fator de rendimento.
            self.ultima_movimentacao = hoje
            if self.saldo > saldo_antes:
                self._registrar("RENDIMENTO", self.saldo - saldo_antes,
                                descricao=f"Rendimento de {meses} mês(es)")
            return True

        return False


    # Atualiza a data depois de aplicar o rendimento
    if meses > 0:
        conta["ultima_movimentacao"] = hoje
    return conta
