from datetime import datetime
import relogio


class Transacao:
    """Registro de uma movimentação feita em uma conta."""

    # Cada tipo sabe se aumenta (entrada) ou diminui (saída) o saldo.
    TIPOS_ENTRADA = ("DEPOSITO", "TRANSFERENCIA_RECEBIDA", "RENDIMENTO")
    TIPOS_SAIDA = ("SAQUE", "TRANSFERENCIA_ENVIADA")
    TIPOS = TIPOS_ENTRADA + TIPOS_SAIDA

    def __init__(self, tipo, valor, data=None, descricao="", saldo_apos=None):
        tipo = str(tipo).upper()
        if tipo not in self.TIPOS:
            raise ValueError(f"Tipo de transação inválido: {tipo}")
        if valor <= 0:
            raise ValueError("O valor da transação deve ser positivo.")

        self.tipo = tipo
        self.valor = float(valor)
        self.data = data or relogio.agora()
        self.descricao = descricao
        # Saldo da conta logo após a transação (facilita o gráfico de evolução).
        self.saldo_apos = saldo_apos

    @property
    def eh_entrada(self):
        return self.tipo in self.TIPOS_ENTRADA

    @property
    def valor_assinado(self):
        # Positivo quando o dinheiro entra, negativo quando sai.
        return self.valor if self.eh_entrada else -self.valor

    def para_dict(self):
        return {
            "tipo": self.tipo,
            "valor": self.valor,
            "data": self.data.isoformat(timespec="seconds"),
            "descricao": self.descricao,
            "saldo_apos": self.saldo_apos,
        }

    @classmethod
    def de_dict(cls, dados):
        return cls(                  # está criando e retornando um novo objeto da classe.
            tipo=dados["tipo"],
            valor=dados["valor"],
            data=datetime.fromisoformat(dados["data"]),
            descricao=dados.get("descricao", ""),
            saldo_apos=dados.get("saldo_apos"),
        )

    def __str__(self):
        sinal = "+" if self.eh_entrada else "-"
        return f"{self.data:%d/%m/%Y %H:%M} | {self.tipo:<22} | {sinal} R$ {self.valor:.2f}"
