import json
import os
from datetime import date

from agencia import Agencia
from cliente import Cliente
from conta import ContaCorrente, ContaPoupanca
from transacao import Transacao
import relogio


class Banco:
    """Coordena os objetos e faz a leitura/gravação dos arquivos JSON."""

    def __init__(self):
        pasta_projeto = os.path.dirname(os.path.abspath(__file__))
        self.arquivo_dados = os.path.join(pasta_projeto, "dados_bancarios.json")

        self.agencia = Agencia()
        self.clientes = []
        self.contas = []

    def buscar_cliente(self, cpf):   # Evita cadastrar clientes duplicados e permite localizar um cliente para realizar outras operações
        for cliente in self.clientes:
            if cliente.cpf == cpf:
                return cliente
        return None

    def buscar_conta(self, numero_conta):  #utilizada em operações que precisam localizar uma conta, ex: removê-la
        for conta in self.contas:
            if str(conta.numero_conta) == str(numero_conta):
                return conta
        return None

    def cadastrar_cliente(self, nome, cpf):
        if self.buscar_cliente(cpf):
            return None

        cliente = Cliente(nome, cpf)
        self.clientes.append(cliente)

        # Mantém os clientes em ordem alfabética.
        self.clientes.sort(key=lambda item: item.nome.lower())

        return cliente

    def criar_conta(self, cliente, tipo, saldo_inicial=0):
        if cliente is None or saldo_inicial < 0:
            return None

        # Permite apenas uma conta de cada tipo por cliente.
        for conta_existente in cliente.contas:
            if conta_existente.tipo == tipo:
                return None

        if tipo == "corrente":
            conta = ContaCorrente(cliente, self.agencia, saldo_inicial)
        elif tipo == "poupanca":
            conta = ContaPoupanca(cliente, self.agencia, saldo_inicial)
        else:
            return None

        # Evita repetir o número de uma conta existente.
        for conta_existente in self.contas:
            while conta.numero_conta == conta_existente.numero_conta:
                conta.numero_conta = conta._gerar_numero()

        self.contas.append(conta)
        cliente.adicionar_conta(conta)         #adiciona nas 3 lista criando relacionamento
        self.agencia.adicionar_conta(conta)

        return conta

    def remover_conta(self, numero_conta):
        """Remove uma conta do banco, do cliente e da agência."""

        conta = self.buscar_conta(numero_conta)

        if conta is None:
            return False

        self.contas.remove(conta)

        if conta in conta.cliente.contas:
            conta.cliente.contas.remove(conta)

        if conta in self.agencia.contas:
            self.agencia.contas.remove(conta)

        return True

    def remover_cliente(self, cpf):
        """Remove o cliente e todas as contas que pertencem a ele."""

        cliente = self.buscar_cliente(cpf)

        if cliente is None:
            return False

        # Cria uma cópia para não alterar a lista durante a iteração.
        contas_cliente = cliente.contas.copy()

        for conta in contas_cliente:
            self.remover_conta(conta.numero_conta)

        self.clientes.remove(cliente)

        return True

    def simular_mes(self):
        """Avança o relógio 1 mês e aplica o rendimento nas poupanças."""

        relogio.avancar_um_mes()

        for conta in self.contas:
            if isinstance(conta, ContaPoupanca):
                conta.aplicar_rendimento()

        self.salvar()

    # PERSISTÊNCIA DOS DADOS EM JSON
    

    def para_dict(self):
        """Converte os objetos do banco em listas e dicionários."""

        clientes = []

        for cliente in self.clientes:
            contas = []

            for conta in cliente.contas:
                transacoes = []

                for transacao in conta.transacoes:
                    transacoes.append(transacao.para_dict())

                dados_conta = {
                    "numero_conta": conta.numero_conta,
                    "tipo": conta.tipo,
                    "saldo": conta.saldo,
                    "ultima_movimentacao": conta.ultima_movimentacao.isoformat(),
                    "transacoes": transacoes
                }

                contas.append(dados_conta)

            dados_cliente = {
                "nome": cliente.nome,
                "cpf": cliente.cpf,
                "contas": contas
            }

            clientes.append(dados_cliente)

        marcos_simulados = []

        for data in relogio.marcos():
            marcos_simulados.append(data.isoformat())

        dados_agencia = {
            "numero": self.agencia.numero,
            "nome": self.agencia.nome,
            "dias_simulados": relogio.dias_simulados(),
            "marcos_simulados": marcos_simulados,
            "clientes": clientes
        }

        return [dados_agencia]

    def salvar(self):
        with open(self.arquivo_dados, "w", encoding="utf-8") as arquivo:
            json.dump(
                self.para_dict(),
                arquivo,
                indent=2,
                ensure_ascii=False
            )

    def carregar(self):
        """Lê o JSON e reconstrói os objetos do banco."""

        if os.path.exists(self.arquivo_dados):
            with open(self.arquivo_dados, "r", encoding="utf-8") as arquivo:
                dados = json.load(arquivo)

            self._reconstruir(dados)

        print(
            f"Dados carregados: {len(self.clientes)} cliente(s) "
            f"e {len(self.contas)} conta(s)."
        )

    def _reconstruir(self, dados):
        """Reconstrói Agência, Cliente, Conta e Transação a partir do JSON."""

        if not dados:
            return

        # O projeto trabalha com apenas uma agência.
        dados_agencia = dados[0]

        self.agencia.numero = dados_agencia.get("numero", 1)
        self.agencia.nome = dados_agencia.get("nome", self.agencia.nome)

        relogio.definir_dias_simulados(
            dados_agencia.get("dias_simulados", 0)
        )

        marcos = []

        for data in dados_agencia.get("marcos_simulados", []):
            marcos.append(date.fromisoformat(data))

        relogio.definir_marcos(marcos)

        for dados_cliente in dados_agencia.get("clientes", []):

            cliente = self.cadastrar_cliente(
                dados_cliente["nome"],
                dados_cliente["cpf"]
            )

            if cliente is None:
                continue

            for dados_conta in dados_cliente.get("contas", []):

                # Cria a conta sem saldo inicial.
                conta = self.criar_conta(
                    cliente,
                    dados_conta["tipo"],
                    0
                )

                if conta is None:
                    continue

                # Restaura os dados que estavam salvos no JSON.
                conta.numero_conta = int(dados_conta["numero_conta"])
                conta.saldo = float(dados_conta["saldo"])

                conta.ultima_movimentacao = date.fromisoformat(
                    dados_conta["ultima_movimentacao"]
                )

                transacoes = []

                for dados_transacao in dados_conta.get("transacoes", []):
                    transacao = Transacao.de_dict(dados_transacao)
                    transacoes.append(transacao)

                conta.transacoes = transacoes
        with self.arquivo_clientes.open("w", encoding="utf-8") as arquivo:
            json.dump(dados_clientes, arquivo, indent=4, ensure_ascii=False)
        with self.arquivo_contas.open("w", encoding="utf-8") as arquivo:
            json.dump(dados_contas, arquivo, indent=4, ensure_ascii=False)
